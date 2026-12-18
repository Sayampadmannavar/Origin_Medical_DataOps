
import re
import json
from pathlib import Path

import numpy as np
import pandas as pd


ROOT_DIR = Path(__file__).resolve().parents[1]
DATA_DIR = ROOT_DIR / "data"
OUTPUT_DIR = ROOT_DIR / "outputs"


def parse_scan_date(value):
    """Parse supported scan-date formats without changing source values."""
    if pd.isna(value):
        return pd.NaT

    text = str(value).strip()

    if not text:
        return pd.NaT

    try:
        if re.fullmatch(r"\d{4}-\d{2}-\d{2}", text):
            return pd.to_datetime(
                text, format="%Y-%m-%d", errors="coerce"
            )

        if re.fullmatch(r"\d{4}-\d{2}-\d{2}T.*", text):
            parsed = pd.to_datetime(text, utc=True, errors="coerce")
            return parsed.tz_convert(None) if not pd.isna(parsed) else pd.NaT

        if re.fullmatch(r"\d{1,2}-[A-Za-z]{3}-\d{4}", text):
            return pd.to_datetime(
                text, format="%d-%b-%Y", errors="coerce"
            )

        if re.fullmatch(r"\d{1,2}/\d{1,2}/\d{4}", text):
            # Existing assumption: MM/DD/YYYY.
            # Ambiguous dates are separately flagged for review.
            return pd.to_datetime(
                text, format="%m/%d/%Y", errors="coerce"
            )

    except (TypeError, ValueError, OverflowError):
        return pd.NaT

    return pd.NaT


def is_ambiguous_scan_date(value):
    """
    Flag slash-separated dates where both MM/DD and DD/MM
    interpretations are possible and produce different dates.

    This function does not change the existing date-parsing assumption.
    """
    if pd.isna(value):
        return False

    text = str(value).strip()

    if not re.fullmatch(r"\d{1,2}/\d{1,2}/\d{4}", text):
        return False

    first, second, _year = map(int, text.split("/"))

    return (
        1 <= first <= 12
        and 1 <= second <= 12
        and first != second
    )


def scan_date_parse_status(value):
    if pd.isna(value) or not str(value).strip():
        return "Missing"

    text = str(value).strip()

    formats = [
        (r"\d{4}-\d{2}-\d{2}", "Parsed: YYYY-MM-DD"),
        (r"\d{4}-\d{2}-\d{2}T.*", "Parsed: ISO timestamp"),
        (r"\d{1,2}-[A-Za-z]{3}-\d{4}", "Parsed: DD-Mon-YYYY"),
        (r"\d{1,2}/\d{1,2}/\d{4}", "Parsed: MM/DD/YYYY assumption"),
    ]

    for pattern, label in formats:
        if re.fullmatch(pattern, text):
            return (
                label
                if not pd.isna(parse_scan_date(text))
                else "Invalid date value"
            )

    return "Unsupported date format"


def normalize_study_id(value):
    if pd.isna(value):
        return np.nan

    value = str(value).strip().upper()

    if not value:
        return np.nan

    if re.fullmatch(r"STU\d{5}", value):
        value = "STU-" + value[3:]

    return value


def normalize_gestational_age(value):
    if pd.isna(value):
        return np.nan

    value = str(value).strip().lower()

    if not value:
        return np.nan

    match = re.fullmatch(r"(\d+)\s*w\s*(\d+)\s*d", value)

    if match:
        weeks, days = map(int, match.groups())

        if 0 <= weeks <= 42 and 0 <= days <= 6:
            return weeks + days / 7

        return np.nan

    match = re.fullmatch(r"(\d+)\s*weeks?", value)

    if match:
        weeks = int(match.group(1))
        return float(weeks) if 0 <= weeks <= 42 else np.nan

    try:
        number = float(value)
        return number if 0 <= number <= 42 else np.nan
    except ValueError:
        return np.nan


def normalize_risk_flag(value):
    """
    Normalize only explicitly documented clinical risk categories.

    Yes/No and numeric codes are deliberately not converted to High/Low.
    """
    if pd.isna(value):
        return np.nan

    value = str(value).strip().lower()

    mapping = {
        "high": "High",
        "low": "Low",
        "normal": "Normal",
    }

    return mapping.get(value, np.nan)


def normalize_binary_risk_flag(value):
    """
    Normalize explicit textual yes/no variants without assigning
    them a High/Low/Normal clinical meaning.
    """
    if pd.isna(value):
        return np.nan

    value = str(value).strip().lower()

    mapping = {
        "yes": "Yes",
        "y": "Yes",
        "no": "No",
        "n": "No",
    }

    return mapping.get(value, np.nan)


def risk_flag_status(value):
    """Describe the raw risk value without inventing clinical meaning."""
    if pd.isna(value) or not str(value).strip():
        return "Missing"

    text = str(value).strip().lower()

    if text in {"high", "low", "normal"}:
        return "Explicit clinical category"

    if text in {"yes", "y", "no", "n"}:
        return "Binary yes/no - meaning unverified"

    if text in {"1", "0"}:
        return "Numeric code - mapping required"

    return "Unrecognized"


def has_risk_flag_value(value):
    """Return whether a non-empty raw risk value was supplied."""
    return not (pd.isna(value) or not str(value).strip())


def normalize_outcome(value):
    if pd.isna(value):
        return np.nan

    value = re.sub(r"\s+", " ", str(value).strip().lower())

    mapping = {
        "livebirth": "Live Birth",
        "live birth": "Live Birth",
        "live_birth": "Live Birth",
        "stillbirth": "Stillbirth",
        "still birth": "Stillbirth"
    }

    return mapping.get(value, np.nan)


def normalize_manufacturer(value):
    if pd.isna(value):
        return np.nan

    original = str(value).strip()
    key = re.sub(r"[^a-z0-9]", "", original.lower())

    mapping = {
        "ge": "GE Healthcare",
        "gehealthcare": "GE Healthcare",
        "philips": "Philips",
        "philipshealthcare": "Philips",
        "canon": "Canon Medical",
        "canonmedical": "Canon Medical",
        "samsung": "Samsung Medison",
        "samsungmedison": "Samsung Medison"
    }

    return mapping.get(key, original if original else np.nan)


def parse_notes(value):
    """
    Parse a JSON object from notes.

    Non-JSON free text, malformed JSON and valid non-object JSON are not
    converted into empty dictionaries for downstream structured analysis.
    The original raw notes column is always preserved by clean_studies().
    """
    if pd.isna(value) or not str(value).strip():
        return {}

    try:
        parsed = json.loads(str(value).strip())
        return parsed if isinstance(parsed, dict) else {}
    except (json.JSONDecodeError, TypeError):
        return {}


def notes_status(value):
    """
    Distinguish missing notes, JSON objects, other valid JSON,
    malformed JSON-like text, and ordinary clinical free text.
    """
    if pd.isna(value) or not str(value).strip():
        return "Missing"

    text = str(value).strip()

    try:
        parsed = json.loads(text)

        if isinstance(parsed, dict):
            return "Valid JSON object"

        return "Valid JSON, not object"

    except (json.JSONDecodeError, TypeError):
        if text.startswith(("{", "[")):
            return "Malformed JSON"

        return "Plain text"


def clean_studies(df):
    df = df.copy()

    df["study_id_clean"] = df["study_id"].apply(normalize_study_id)

    # Preserve original scan_date and create parsed helper columns.
    df["scan_date_parsed"] = pd.to_datetime(
        df["scan_date"].apply(parse_scan_date),
        errors="coerce"
    )

    df["scan_date_parse_status"] = df["scan_date"].apply(
        scan_date_parse_status
    )

    # New: flag ambiguous slash-separated dates for source-owner review.
    df["scan_date_ambiguous_format_flag"] = (
        df["scan_date"].apply(is_ambiguous_scan_date)
    )

    df["gestational_age_weeks"] = (
        df["gestational_age_at_scan"].apply(normalize_gestational_age)
    )

    df["risk_flag_clean"] = df["risk_flag"].apply(normalize_risk_flag)

    df["risk_flag_binary_clean"] = (
        df["risk_flag"].apply(normalize_binary_risk_flag)
    )

    df["risk_flag_status"] = df["risk_flag"].apply(risk_flag_status)

    df["risk_flag_value_present"] = (
        df["risk_flag"].apply(has_risk_flag_value)
    )

    df["outcome_clean"] = df["outcome"].apply(normalize_outcome)

    df["notes_status"] = df["notes"].apply(notes_status)

    df["notes_json"] = df["notes"].apply(
        lambda value: (
            json.dumps(parse_notes(value))
            if notes_status(value) == "Valid JSON object"
            else pd.NA
        )
    )

    df["maternal_age_numeric"] = pd.to_numeric(
        df["maternal_age"], errors="coerce"
    )

    df["maternal_age_review_flag"] = (
        df["maternal_age_numeric"].notna()
        & ~df["maternal_age_numeric"].between(12, 55)
    )

    df["birth_weight_numeric"] = pd.to_numeric(
        df["birth_weight_g"], errors="coerce"
    )

    df["birth_weight_unit_review_flag"] = (
        df["birth_weight_numeric"].notna()
        & df["birth_weight_numeric"].between(0, 10)
    )

    return df


def clean_biometry(df):
    df = df.copy()

    df["study_id_clean"] = df["study_id"].apply(normalize_study_id)

    df["device_manufacturer_clean"] = (
        df["device_manufacturer"].apply(normalize_manufacturer)
    )

    for column in ["bpd_mm", "hc_mm", "ac_mm", "fl_mm"]:
        df[column + "_numeric"] = pd.to_numeric(
            df[column], errors="coerce"
        )

    # Cross-field engineering screen only. Not a clinical diagnosis.
    from src.config import (
        AC_HC_RATIO_REVIEW_MIN,
        AC_HC_RATIO_REVIEW_MAX,
    )

    valid_pair = (
        df["ac_mm_numeric"].notna()
        & df["hc_mm_numeric"].notna()
        & df["ac_mm_numeric"].gt(0)
        & df["hc_mm_numeric"].gt(0)
    )

    df["ac_hc_ratio"] = pd.NA

    df.loc[valid_pair, "ac_hc_ratio"] = (
        df.loc[valid_pair, "ac_mm_numeric"]
        / df.loc[valid_pair, "hc_mm_numeric"]
    )

    df["ac_hc_ratio"] = pd.to_numeric(
        df["ac_hc_ratio"], errors="coerce"
    )

    df["ac_hc_ratio_review_flag"] = (
        valid_pair
        & (
            df["ac_hc_ratio"].lt(AC_HC_RATIO_REVIEW_MIN)
            | df["ac_hc_ratio"].gt(AC_HC_RATIO_REVIEW_MAX)
        )
    )

    return df


def main():
    print("\nDATA CLEANING STARTED")
    print("=" * 45)

    studies_path = DATA_DIR / "patient_studies.csv"
    biometry_path = DATA_DIR / "fetal_biometry.csv"

    if not studies_path.exists():
        raise FileNotFoundError(studies_path)

    if not biometry_path.exists():
        raise FileNotFoundError(biometry_path)

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    studies_raw = pd.read_csv(studies_path, dtype=str)
    biometry_raw = pd.read_csv(biometry_path, dtype=str)

    print("Patient study rows:", len(studies_raw))
    print("Biometry rows:", len(biometry_raw))

    cleaned_studies = clean_studies(studies_raw)
    cleaned_biometry = clean_biometry(biometry_raw)

    cleaned_studies.to_csv(
        OUTPUT_DIR / "studies_cleaned_all_rows.csv",
        index=False
    )

    cleaned_biometry.to_csv(
        OUTPUT_DIR / "biometry_cleaned_all_rows.csv",
        index=False
    )

    print("\nCLEANING RESULTS")
    print("=" * 45)

    print(
        "Unparsed gestational age:",
        cleaned_studies["gestational_age_weeks"].isna().sum()
    )

    print(
        "Unparsed scan dates:",
        cleaned_studies["scan_date_parsed"].isna().sum()
    )

    print(
        "Ambiguous scan dates requiring confirmation:",
        cleaned_studies["scan_date_ambiguous_format_flag"].sum()
    )

    print(
        "Missing/unrecognized risk flags:",
        cleaned_studies["risk_flag_status"].isin(
            ["Missing", "Unrecognized"]
        ).sum()
    )

    print(
        "Binary yes/no values requiring source-definition confirmation:",
        cleaned_studies["risk_flag_status"].eq(
            "Binary yes/no - meaning unverified"
        ).sum()
    )

    print(
        "Numeric risk codes requiring a data dictionary:",
        cleaned_studies["risk_flag_status"].eq(
            "Numeric code - mapping required"
        ).sum()
    )

    print(
        "Missing/unmapped outcomes:",
        cleaned_studies["outcome_clean"].isna().sum()
    )

    print("\nNotes status:")
    print(cleaned_studies["notes_status"].value_counts().to_string())

    print("\nManufacturers:")
    print(
        cleaned_biometry["device_manufacturer_clean"]
        .value_counts(dropna=False)
        .to_string()
    )

    print("\nCleaned files saved in outputs folder.")
    print("\nDATA CLEANING COMPLETED SUCCESSFULLY.")


if __name__ == "__main__":
    main()
