
"""Auditable end-to-end prenatal imaging data pipeline."""

import json

import pandas as pd

from src.config import (
    STUDIES_FILE,
    BIOMETRY_FILE,
    OUTPUT_DIR,
    STUDY_REQUIRED_COLUMNS,
    BIOMETRY_REQUIRED_COLUMNS,
    CLINIC_THRESHOLDS,
    CORE_FIELDS,
)

from src.data_cleaning import clean_studies, clean_biometry
from src.data_validation import validate_columns
from src.reporting import build_clinic_summary, plot_clinic_summary


def add_issue(
    issues,
    frame,
    mask,
    source_dataset,
    issue_type,
    source_column,
    detail,
):
    """Append source-traceable data-quality issue records."""

    selected = frame.loc[mask.fillna(False)].copy()

    if selected.empty:
        return

    if source_column in selected.columns:
        selected["raw_value"] = selected[source_column]
    else:
        selected["raw_value"] = pd.NA

    selected["source_dataset"] = source_dataset
    selected["issue_type"] = issue_type
    selected["source_column"] = source_column
    selected["issue_detail"] = detail

    context_columns = [
        column
        for column in [
            "study_id",
            "study_id_clean",
            "patient_id",
            "clinic_id",
        ]
        if column in selected.columns
    ]

    output_columns = [
        "source_dataset",
        "source_row_number",
        *context_columns,
        "issue_type",
        "source_column",
        "raw_value",
        "issue_detail",
    ]

    if "ac_hc_ratio" in selected.columns:
        output_columns.append("ac_hc_ratio")

    output_columns = list(dict.fromkeys(output_columns))

    issues.append(selected[output_columns].copy())


def build_quality_summary(quality_issues):
    """Summarize issue records without failing on empty data."""

    if quality_issues.empty:
        return pd.DataFrame(
            columns=["issue_type", "issue_record_count"]
        )

    return (
        quality_issues.groupby("issue_type")
        .size()
        .rename("issue_record_count")
        .reset_index()
    )


def split_exact_duplicate_studies(studies_raw, studies_clean):
    """Separate exact duplicate source rows from retained studies."""

    duplicate_mask = studies_raw.duplicated(
        subset=list(studies_raw.columns),
        keep="first",
    )

    retained = studies_clean.loc[~duplicate_mask].copy()
    duplicates = studies_clean.loc[duplicate_mask].copy()

    return retained, duplicates


def merge_studies_with_biometry(studies, biometry):
    """
    Left-join patient studies to biometry.

    Missing study keys are retained on the left but excluded
    from the right side to prevent null-to-null matching.
    """

    valid_biometry = biometry[
        biometry["study_id_clean"].notna()
    ].copy()

    # Give each source row number a clear name in the merged output.
    study_merge = studies.rename(
        columns={
            "source_row_number": "study_source_row_number"
        }
    )

    biometry_merge = valid_biometry.drop(
        columns=["study_id"]
    ).rename(
        columns={
            "source_row_number": "biometry_source_row_number"
        }
    )

    return study_merge.merge(
        biometry_merge,
        on="study_id_clean",
        how="left",
        validate="one_to_many",
        indicator="biometry_match",
    )


def apply_early_review_flags(studies):
    """Apply configured clinic thresholds as operational review flags."""

    result = studies.copy()

    result["clinic_ga_threshold_weeks"] = (
        result["clinic_id"].map(CLINIC_THRESHOLDS)
    )

    result["early_review_evaluable"] = (
        result["gestational_age_weeks"].notna()
        & result["clinic_ga_threshold_weeks"].notna()
    )

    result["early_review_flag"] = False

    eligible = result["early_review_evaluable"]

    result.loc[eligible, "early_review_flag"] = (
        result.loc[eligible, "gestational_age_weeks"]
        < result.loc[eligible, "clinic_ga_threshold_weeks"]
    )

    result["early_review_status"] = "Not evaluable"

    result.loc[
        eligible & result["early_review_flag"],
        "early_review_status",
    ] = "Flagged for early review"

    result.loc[
        eligible & ~result["early_review_flag"],
        "early_review_status",
    ] = "Within threshold"

    return result


def create_quality_issues(studies, biometry):
    """Generate source-traceable data-quality issue records."""

    issues = []

    # --------------------------------------------------
    # Patient-study data issues
    # --------------------------------------------------

    add_issue(
        issues,
        studies,
        studies["patient_id"].isna()
        | studies["patient_id"].astype("string").str.strip().eq(""),
        "patient_studies",
        "patient_id_missing",
        "patient_id",
        "Patient identifier is missing.",
    )

    add_issue(
        issues,
        studies,
        studies["clinic_id"].isna()
        | studies["clinic_id"].astype("string").str.strip().eq(""),
        "patient_studies",
        "clinic_id_missing",
        "clinic_id",
        "Clinic identifier is missing.",
    )

    add_issue(
        issues,
        studies,
        studies["study_id_clean"].isna(),
        "patient_studies",
        "study_join_key_missing",
        "study_id",
        "Study identifier is missing or cannot be normalized.",
    )

    add_issue(
        issues,
        studies,
        studies["gestational_age_weeks"].isna(),
        "patient_studies",
        "gestational_age_review",
        "gestational_age_at_scan",
        "Missing, unsupported or out-of-range gestational age.",
    )

    add_issue(
        issues,
        studies,
        studies["scan_date_parsed"].isna(),
        "patient_studies",
        "scan_date_review",
        "scan_date",
        "Missing or unparseable scan date.",
    )

    # New: slash-separated dates with two possible interpretations.
    # The parsed date is retained using the existing MM/DD/YYYY
    # assumption; this issue requests source-owner confirmation.
    if "scan_date_ambiguous_format_flag" in studies.columns:
        add_issue(
            issues,
            studies,
            studies["scan_date_ambiguous_format_flag"].fillna(False),
            "patient_studies",
            "ambiguous_scan_date_format",
            "scan_date",
            (
                "Slash-separated date is valid under both MM/DD/YYYY "
                "and DD/MM/YYYY interpretations. The existing "
                "MM/DD/YYYY parsing assumption was retained. "
                "Confirm the source-system date convention."
            ),
        )

    add_issue(
        issues,
        studies,
        studies["risk_flag_status"].isin(
            ["Missing", "Unrecognized"]
        ),
        "patient_studies",
        "risk_flag_review",
        "risk_flag",
        (
            "Missing or unrecognized risk value. "
            "No clinical category was inferred."
        ),
    )

    add_issue(
        issues,
        studies,
        studies["risk_flag_status"].isin([
            "Binary yes/no - meaning unverified",
            "Numeric code - mapping required",
        ]),
        "patient_studies",
        "risk_flag_semantics_review",
        "risk_flag",
        (
            "Risk value is present, but its clinical meaning must be "
            "confirmed from the source-system data dictionary. "
            "It was not converted to High, Low or Normal."
        ),
    )

    add_issue(
        issues,
        studies,
        studies["outcome_clean"].isna(),
        "patient_studies",
        "outcome_review",
        "outcome",
        "Missing or unrecognized outcome.",
    )

    add_issue(
        issues,
        studies,
        studies["notes_status"].eq("Malformed JSON"),
        "patient_studies",
        "malformed_notes_json",
        "notes",
        (
            "Notes look like a JSON object or array but cannot be parsed. "
            "Original notes text is preserved."
        ),
    )

    add_issue(
        issues,
        studies,
        studies["notes_status"].eq("Valid JSON, not object"),
        "patient_studies",
        "notes_json_not_object",
        "notes",
        (
            "Notes contain syntactically valid JSON, but the value is not "
            "a JSON object; it was not expanded into structured fields."
        ),
    )

    add_issue(
        issues,
        studies,
        studies["maternal_age_review_flag"],
        "patient_studies",
        "maternal_age_review",
        "maternal_age",
        (
            "Outside broad automated review range 12-55. "
            "No correction applied."
        ),
    )

    # Existing suspicious-unit check.
    add_issue(
        issues,
        studies,
        studies["birth_weight_unit_review_flag"],
        "patient_studies",
        "birth_weight_unit_review",
        "birth_weight_g",
        (
            "Value may indicate unit inconsistency. "
            "No automatic conversion applied."
        ),
    )

    # New: distinguish missing, nonnumeric and nonpositive birth weights.
    # These checks are conditional to preserve compatibility with
    # smaller unit-test DataFrames that do not contain these columns.
    if (
        "birth_weight_g" in studies.columns
        and "birth_weight_numeric" in studies.columns
    ):
        birth_weight_raw = studies["birth_weight_g"].astype("string")
        birth_weight_missing = (
            studies["birth_weight_g"].isna()
            | birth_weight_raw.str.strip().eq("").fillna(False)
        )

        birth_weight_numeric = studies["birth_weight_numeric"]

        add_issue(
            issues,
            studies,
            birth_weight_missing,
            "patient_studies",
            "birth_weight_missing",
            "birth_weight_g",
            "Birth weight is missing. No value was imputed.",
        )

        add_issue(
            issues,
            studies,
            ~birth_weight_missing & birth_weight_numeric.isna(),
            "patient_studies",
            "birth_weight_nonnumeric",
            "birth_weight_g",
            (
                "Birth weight is present but cannot be converted "
                "to a numeric value. Original value is preserved."
            ),
        )

        add_issue(
            issues,
            studies,
            birth_weight_numeric.notna()
            & birth_weight_numeric.le(0),
            "patient_studies",
            "birth_weight_nonpositive",
            "birth_weight_g",
            (
                "Birth weight is zero or negative. "
                "Flagged for review; no correction applied."
            ),
        )

    add_issue(
        issues,
        studies,
        ~studies["early_review_evaluable"],
        "patient_studies",
        "early_review_not_evaluable",
        "gestational_age_at_scan",
        (
            "Cannot evaluate without valid gestational age "
            "and known clinic threshold."
        ),
    )

    # --------------------------------------------------
    # Biometry data issues
    # --------------------------------------------------

    add_issue(
        issues,
        biometry,
        biometry["study_id_clean"].isna(),
        "fetal_biometry",
        "biometry_join_key_missing",
        "study_id",
        "Biometry study identifier is missing or invalid.",
    )

    add_issue(
        issues,
        biometry,
        biometry["image_path"].isna()
        | biometry["image_path"].astype("string").str.strip().eq(""),
        "fetal_biometry",
        "biometry_image_path_missing",
        "image_path",
        "Image path is missing.",
    )

    # Broad engineering screen only; not a clinical reference range.
    if "ac_hc_ratio_review_flag" in biometry.columns:
        add_issue(
            issues,
            biometry,
            biometry["ac_hc_ratio_review_flag"].fillna(False),
            "fetal_biometry",
            "ac_hc_scale_or_definition_review",
            "ac_mm",
            (
                "AC/HC ratio is outside the broad engineering review band "
                "0.5-1.5. Confirm measurement units, field definition, and "
                "source-system mapping with the clinical data owner. "
                "No conversion or correction was applied."
            ),
        )

    for column in [
        "bpd_mm_numeric",
        "hc_mm_numeric",
        "ac_mm_numeric",
        "fl_mm_numeric",
    ]:
        original_column = column.replace("_numeric", "")

        add_issue(
            issues,
            biometry,
            biometry[column].isna(),
            "fetal_biometry",
            "biometry_measurement_missing_or_nonnumeric",
            original_column,
            "Measurement is missing or cannot be converted to a number.",
        )

        add_issue(
            issues,
            biometry,
            biometry[column].notna() & biometry[column].le(0),
            "fetal_biometry",
            "biometry_measurement_nonpositive",
            original_column,
            "Measurement is zero or negative; flagged for review.",
        )

    if issues:
        return pd.concat(issues, ignore_index=True)

    return pd.DataFrame(
        columns=[
            "source_dataset",
            "source_row_number",
            "study_id",
            "study_id_clean",
            "patient_id",
            "clinic_id",
            "issue_type",
            "source_column",
            "raw_value",
            "issue_detail",
        ]
    )


def run_pipeline():

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    # 1. Validate and load original source data.

    for path in [STUDIES_FILE, BIOMETRY_FILE]:
        if not path.exists():
            raise FileNotFoundError(
                f"Required input file not found: {path}"
            )

    studies_raw = pd.read_csv(STUDIES_FILE, dtype="string")
    biometry_raw = pd.read_csv(BIOMETRY_FILE, dtype="string")

    validate_columns(
        studies_raw,
        STUDY_REQUIRED_COLUMNS,
        STUDIES_FILE.name,
    )

    validate_columns(
        biometry_raw,
        BIOMETRY_REQUIRED_COLUMNS,
        BIOMETRY_FILE.name,
    )

    # 2. Clean both datasets.

    studies_clean = clean_studies(studies_raw)
    biometry_clean = clean_biometry(biometry_raw)

    # Preserve original CSV row numbers. Header is row 1.
    studies_clean["source_row_number"] = studies_clean.index + 2
    biometry_clean["source_row_number"] = biometry_clean.index + 2

    studies_clean.to_csv(
        OUTPUT_DIR / "studies_cleaned_all_rows.csv",
        index=False,
    )

    biometry_clean.to_csv(
        OUTPUT_DIR / "biometry_cleaned_all_rows.csv",
        index=False,
    )

    # 3. Dedicated AC/HC review extract.

    ac_hc_review_columns = [
        "source_row_number",
        "study_id",
        "study_id_clean",
        "ac_mm",
        "hc_mm",
        "ac_mm_numeric",
        "hc_mm_numeric",
        "ac_hc_ratio",
    ]

    ac_hc_review = biometry_clean.loc[
        biometry_clean["ac_hc_ratio_review_flag"],
        ac_hc_review_columns,
    ].copy()

    ac_hc_review["review_reason"] = (
        "Potential scale/unit/field-definition mismatch; "
        "confirm with source owner. No automatic correction applied."
    )

    ac_hc_review.to_csv(
        OUTPUT_DIR / "ac_hc_measurement_review.csv",
        index=False,
    )

    # 4. Remove exact duplicate patient-study records.

    studies, exact_duplicates = split_exact_duplicate_studies(
        studies_raw,
        studies_clean,
    )

    exact_duplicates.to_csv(
        OUTPUT_DIR / "exact_duplicate_study_rows_removed.csv",
        index=False,
    )

    # 5. Identify non-identical repeated study identifiers.

    repeated = studies[
        studies["study_id_clean"].notna()
        & studies["study_id_clean"].duplicated(keep=False)
    ].copy()

    repeated.to_csv(
        OUTPUT_DIR / "nonidentical_repeated_study_ids.csv",
        index=False,
    )

    if not repeated.empty:
        raise ValueError(
            "Conflicting non-identical patient study IDs found. "
            "Review outputs/nonidentical_repeated_study_ids.csv."
        )

    # 6. Audit missing join keys.

    missing_study_key = studies[
        studies["study_id_clean"].isna()
    ].copy()

    missing_biometry_key = biometry_clean[
        biometry_clean["study_id_clean"].isna()
    ].copy()

    missing_study_key.to_csv(
        OUTPUT_DIR / "studies_missing_join_key.csv",
        index=False,
    )

    missing_biometry_key.to_csv(
        OUTPUT_DIR / "biometry_missing_join_key.csv",
        index=False,
    )

    # 7. Left join while retaining every patient study.

    analysis = merge_studies_with_biometry(
        studies,
        biometry_clean,
    )

    analysis = apply_early_review_flags(analysis)

    analysis.to_csv(
        OUTPUT_DIR / "analysis_ready.csv",
        index=False,
    )

    # 8. Find unmatched source records.

    valid_biometry_keys = set(
        biometry_clean.loc[
            biometry_clean["study_id_clean"].notna(),
            "study_id_clean",
        ]
    )

    valid_study_keys = set(
        studies.loc[
            studies["study_id_clean"].notna(),
            "study_id_clean",
        ]
    )

    unmatched_studies = studies[
        studies["study_id_clean"].isna()
        | ~studies["study_id_clean"].isin(valid_biometry_keys)
    ]

    unmatched_biometry = biometry_clean[
        biometry_clean["study_id_clean"].isna()
        | ~biometry_clean["study_id_clean"].isin(valid_study_keys)
    ]

    unmatched_studies.to_csv(
        OUTPUT_DIR / "unmatched_patient_studies.csv",
        index=False,
    )

    unmatched_biometry.to_csv(
        OUTPUT_DIR / "unmatched_biometry_rows.csv",
        index=False,
    )

    # 9. Build study-level metrics, not duplicated joined-row metrics.

    biometry_counts = (
        biometry_clean[
            biometry_clean["study_id_clean"].notna()
        ]
        .groupby("study_id_clean")
        .size()
    )

    study_metrics = studies.copy()

    study_metrics["biometry_record_count"] = (
        study_metrics["study_id_clean"]
        .map(biometry_counts)
        .fillna(0)
        .astype(int)
    )

    study_metrics["has_biometry"] = (
        study_metrics["biometry_record_count"] > 0
    )

    study_metrics = apply_early_review_flags(study_metrics)

    summary = build_clinic_summary(study_metrics)

    summary.to_csv(
        OUTPUT_DIR / "clinic_summary.csv",
        index=False,
    )

    plot_clinic_summary(
        summary,
        OUTPUT_DIR / "clinic_summary.png",
    )

    # 10. Generate detailed quality issues.

    studies_for_quality = apply_early_review_flags(studies)

    quality = create_quality_issues(
        studies_for_quality,
        biometry_clean,
    )

    quality.to_csv(
        OUTPUT_DIR / "data_quality_issues.csv",
        index=False,
    )

    quality_summary = build_quality_summary(quality)

    quality_summary.to_csv(
        OUTPUT_DIR / "data_quality_summary.csv",
        index=False,
    )

    # 11. Create join audit.

    ambiguous_date_count = (
        int(studies["scan_date_ambiguous_format_flag"].fillna(False).sum())
        if "scan_date_ambiguous_format_flag" in studies.columns
        else 0
    )

    join_audit = pd.DataFrame(
        [
            ("Original patient study rows", len(studies_raw)),
            ("Original biometry rows", len(biometry_raw)),
            ("Exact duplicate study rows removed", len(exact_duplicates)),
            ("Studies after deduplication", len(studies)),
            ("Biometry rows retained", len(biometry_clean)),
            (
                "Studies with multiple biometry records",
                int((biometry_counts > 1).sum()),
            ),
            ("Analysis-ready rows", len(analysis)),
            ("Unmatched patient studies", len(unmatched_studies)),
            ("Unmatched biometry rows", len(unmatched_biometry)),
            ("Studies missing join keys", len(missing_study_key)),
            ("Biometry missing join keys", len(missing_biometry_key)),
            ("Ambiguous scan dates requiring confirmation", ambiguous_date_count),
        ],
        columns=["check", "count"],
    )

    join_audit.to_csv(
        OUTPUT_DIR / "join_audit.csv",
        index=False,
    )

    # 12. Generate run metadata.

    metadata = {
        "patient_study_input_rows": int(len(studies_raw)),
        "biometry_input_rows": int(len(biometry_raw)),
        "exact_duplicate_study_rows_removed": int(len(exact_duplicates)),
        "patient_studies_after_deduplication": int(len(studies)),
        "biometry_rows_retained": int(len(biometry_clean)),
        "studies_with_multiple_biometry_records": int(
            (biometry_counts > 1).sum()
        ),
        "analysis_ready_rows": int(len(analysis)),
        "unmatched_patient_studies": int(len(unmatched_studies)),
        "unmatched_biometry_rows": int(len(unmatched_biometry)),
        "data_quality_issue_records": int(len(quality)),
        "ambiguous_scan_date_records": ambiguous_date_count,
        "ac_hc_scale_or_definition_review_records": int(
            biometry_clean["ac_hc_ratio_review_flag"].sum()
        ),
        "early_review_flagged_studies": int(
            study_metrics["early_review_flag"].sum()
        ),
        "early_review_evaluable_studies": int(
            study_metrics["early_review_evaluable"].sum()
        ),
        "early_review_not_evaluable_studies": int(
            (~study_metrics["early_review_evaluable"]).sum()
        ),
        "core_fields_used": CORE_FIELDS,
        "core_completeness_definition": (
            "Percentage of non-missing core fields per study, "
            "averaged by clinic."
        ),
        "high_risk_metric_definition": (
            "Counts explicit normalized High labels only. "
            "Yes/No and numeric codes are not classified as High/Low/Normal."
        ),
        "risk_flag_completeness_definition": (
            "A non-empty raw risk_flag value counts as populated for "
            "completeness only; this does not validate its clinical meaning."
        ),
        "assumptions": [
            "Only exact duplicate patient-study rows are removed.",
            "Conflicting non-identical study IDs stop processing.",
            "All patient studies are retained in the left join.",
            "Multiple biometry records per study are retained.",
            "Null join keys are never matched to each other.",
            "Missing clinical values are not imputed.",
            "Explicit textual Yes/No values are not mapped to High/Low/Normal.",
            "Numeric risk codes are not mapped without a source data dictionary.",
            "Risk-field completeness measures non-empty input, not semantic validity.",
            "Birth-weight units are not automatically converted.",
            "Missing, nonnumeric and nonpositive birth weights are separately flagged.",
            "Ambiguous slash-separated dates retain the MM/DD/YYYY assumption "
            "and require source-system confirmation.",
            "AC/HC ratio outside 0.5-1.5 is an engineering review flag only, "
            "not a clinical reference range.",
            "Original measurements are preserved pending confirmation of units "
            "and field definition.",
            "Early-review flags are operational, not diagnostic.",
            "Quality issue counts represent issue records, "
            "not unique patients or studies.",
        ],
    }

    (OUTPUT_DIR / "run_metadata.json").write_text(
        json.dumps(metadata, indent=2),
        encoding="utf-8",
    )

    # 13. Print pipeline results.

    print("\nPIPELINE COMPLETED SUCCESSFULLY")
    print("=" * 45)
    print("Original patient study rows:", len(studies_raw))
    print("Original biometry rows:", len(biometry_raw))
    print("Exact duplicate study rows removed:", len(exact_duplicates))
    print("Studies after deduplication:", len(studies))
    print("Biometry rows retained:", len(biometry_clean))
    print("Analysis-ready rows:", len(analysis))
    print("Unmatched patient studies:", len(unmatched_studies))
    print("Unmatched biometry rows:", len(unmatched_biometry))
    print("Data quality issue records:", len(quality))
    print("Ambiguous scan dates requiring confirmation:", ambiguous_date_count)
    print(
        "AC/HC scale-or-definition review records:",
        int(biometry_clean["ac_hc_ratio_review_flag"].sum()),
    )
    print(
        "Early-review flagged studies:",
        int(study_metrics["early_review_flag"].sum()),
    )
    print(
        "Early-review evaluable studies:",
        int(study_metrics["early_review_evaluable"].sum()),
    )
    print(
        "Early-review not evaluable studies:",
        int((~study_metrics["early_review_evaluable"]).sum()),
    )

    return analysis, summary, quality


def main():
    run_pipeline()


if __name__ == "__main__":
    main()
