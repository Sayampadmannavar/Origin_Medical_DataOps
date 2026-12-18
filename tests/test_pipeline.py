
import pandas as pd
import pytest

from src.data_cleaning import (
    normalize_gestational_age,
    normalize_study_id,
    parse_notes,
    notes_status,
    parse_scan_date,
    clean_studies,
)

from src.pipeline import (
    apply_early_review_flags,
    merge_studies_with_biometry,
    split_exact_duplicate_studies,
    build_quality_summary,
)

from src.reporting import build_clinic_summary


# --------------------------------------------------
# 1. Gestational age tests
# --------------------------------------------------

def test_gestational_age_weeks_days():
    assert normalize_gestational_age("24w3d") == pytest.approx(
        24 + 3 / 7
    )


def test_gestational_age_weeks():
    assert normalize_gestational_age("26 weeks") == 26.0


def test_invalid_gestational_age():
    assert pd.isna(normalize_gestational_age("148"))
    assert pd.isna(normalize_gestational_age("24w8d"))
    assert pd.isna(normalize_gestational_age("-4"))


# --------------------------------------------------
# 2. Study ID tests
# --------------------------------------------------

def test_study_id_normalization():
    assert normalize_study_id(" stu00105 ") == "STU-00105"


def test_missing_study_id():
    assert pd.isna(normalize_study_id(None))
    assert pd.isna(normalize_study_id(" "))


# --------------------------------------------------
# 3. Notes JSON tests
# --------------------------------------------------

def test_valid_notes_json():
    assert parse_notes(
        '{"presentation":"cephalic"}'
    ) == {"presentation": "cephalic"}


def test_invalid_notes_json():
    assert parse_notes("{bad json") == {}
    assert notes_status("{bad json") == "Invalid JSON"


def test_missing_notes():
    assert notes_status(None) == "Missing"


# --------------------------------------------------
# 4. Scan date tests
# --------------------------------------------------

def test_scan_date_iso_format():
    result = parse_scan_date("2024-01-15")

    assert result == pd.Timestamp("2024-01-15")


def test_scan_date_named_month_format():
    result = parse_scan_date("15-Jan-2024")

    assert result == pd.Timestamp("2024-01-15")


def test_scan_date_iso_timestamp():
    result = parse_scan_date("2024-01-15T10:30:00Z")

    assert result == pd.Timestamp("2024-01-15 10:30:00")


def test_invalid_scan_date():
    assert pd.isna(parse_scan_date("2024-99-99"))
    assert pd.isna(parse_scan_date("invalid"))


# --------------------------------------------------
# 5. Early-review tests
# --------------------------------------------------

def test_early_review_threshold():
    frame = pd.DataFrame({
        "clinic_id": ["CLN-01", "CLN-01"],
        "gestational_age_weeks": [17.5, 18.0],
    })

    result = apply_early_review_flags(frame)

    assert result["early_review_flag"].tolist() == [
        True,
        False,
    ]


def test_unknown_clinic_not_evaluable():
    frame = pd.DataFrame({
        "clinic_id": ["UNKNOWN"],
        "gestational_age_weeks": [12.0],
    })

    result = apply_early_review_flags(frame)

    assert not result.loc[0, "early_review_evaluable"]
    assert not result.loc[0, "early_review_flag"]


def test_missing_gestational_age_not_evaluable():
    frame = pd.DataFrame({
        "clinic_id": ["CLN-01"],
        "gestational_age_weeks": [None],
    })

    result = apply_early_review_flags(frame)

    assert not result.loc[0, "early_review_evaluable"]


# --------------------------------------------------
# 6. Join behavior tests
# --------------------------------------------------

def test_join_preserves_study_with_missing_key():
    studies = pd.DataFrame({
        "study_id_clean": ["STU-001", pd.NA],
        "patient_id": ["P1", "P2"],
    })

    biometry = pd.DataFrame({
        "study_id": ["STU-001"],
        "study_id_clean": ["STU-001"],
        "bpd_mm_numeric": [120.0],
    })

    result = merge_studies_with_biometry(
        studies,
        biometry,
    )

    assert len(result) == 2
    assert result["patient_id"].tolist() == ["P1", "P2"]
    assert result["bpd_mm_numeric"].notna().sum() == 1


def test_join_retains_multiple_biometry_records():
    studies = pd.DataFrame({
        "study_id_clean": ["STU-001"],
        "patient_id": ["P1"],
    })

    biometry = pd.DataFrame({
        "study_id": ["STU-001", "STU-001"],
        "study_id_clean": ["STU-001", "STU-001"],
        "bpd_mm_numeric": [120.0, 121.0],
    })

    result = merge_studies_with_biometry(
        studies,
        biometry,
    )

    assert len(result) == 2


# --------------------------------------------------
# 7. Duplicate handling tests
# --------------------------------------------------

def test_exact_duplicate_study_rows():
    raw = pd.DataFrame({
        "study_id": ["STU-001", "STU-001"],
        "patient_id": ["P1", "P1"],
    })

    cleaned = raw.copy()

    retained, duplicates = split_exact_duplicate_studies(
        raw,
        cleaned,
    )

    assert len(retained) == 1
    assert len(duplicates) == 1


# --------------------------------------------------
# 8. Quality summary tests
# --------------------------------------------------

def test_empty_quality_summary():
    empty = pd.DataFrame(
        columns=["issue_type"]
    )

    result = build_quality_summary(empty)

    assert result.empty
    assert "issue_record_count" in result.columns


def test_quality_summary_counts():
    issues = pd.DataFrame({
        "issue_type": [
            "missing_patient_id",
            "missing_patient_id",
            "invalid_notes_json",
        ]
    })

    result = build_quality_summary(issues)

    counts = result.set_index("issue_type")[
        "issue_record_count"
    ]

    assert counts["missing_patient_id"] == 2
    assert counts["invalid_notes_json"] == 1


# --------------------------------------------------
# 9. Reporting tests
# --------------------------------------------------

def test_clinic_summary_counts_explicit_high_labels():
    frame = pd.DataFrame({
        "clinic_id": ["CLN-01", "CLN-01"],
        "study_id_clean": ["STU-001", "STU-002"],
        "patient_id": ["P1", "P2"],
        "scan_date_parsed": [
            pd.Timestamp("2024-01-01"),
            pd.Timestamp("2024-01-02"),
        ],
        "gestational_age_weeks": [24.0, 25.0],
        "maternal_age_numeric": [30, 29],
        "risk_flag_clean": ["High", "Low"],
        "has_biometry": [True, False],
        "biometry_record_count": [2, 0],
        "early_review_evaluable": [True, True],
        "early_review_flag": [False, False],
    })

    result = build_clinic_summary(frame)

    assert result.loc[
        0, "total_studies"
    ] == 2

    assert result.loc[
        0, "studies_with_biometry"
    ] == 1

    assert result.loc[
        0, "total_biometry_records"
    ] == 2

    assert result.loc[
        0, "explicit_high_risk_label_studies"
    ] == 1


def test_empty_clinic_summary():
    result = build_clinic_summary(
        pd.DataFrame()
    )

    assert result.empty
