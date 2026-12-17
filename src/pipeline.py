
import json

import pandas as pd

from src.config import (
    OUTPUT_DIR,
    STUDIES_FILE,
    BIOMETRY_FILE,
    STUDY_REQUIRED_COLUMNS,
    BIOMETRY_REQUIRED_COLUMNS,
    CLINIC_THRESHOLDS,
    CORE_FIELDS
)

from src.data_cleaning import (
    clean_studies,
    clean_biometry
)

from src.data_validation import validate_columns

from src.reporting import (
    build_clinic_summary,
    save_clinic_chart
)

def add_issue(
    issues,
    frame,
    mask,
    issue_type,
    source_column,
    detail
):
    """Append selected data-quality issues to the report."""

    selected = frame.loc[
        mask.fillna(False)
    ].copy()

    if selected.empty:
        return

    selected["issue_type"] = issue_type
    selected["source_column"] = source_column
    selected["issue_detail"] = detail

    issues.append(selected)

def apply_early_review_flag(studies, thresholds=None):
    """
    Apply clinic-specific operational early-review thresholds.

    A study is evaluable only when both gestational age
    and clinic threshold are available.
    """

    result = studies.copy()

    if thresholds is None:
        thresholds = CLINIC_THRESHOLDS

    threshold_map = result["clinic_id"].map(
        thresholds
    )

    result["early_review_threshold_weeks"] = (
        pd.to_numeric(
            threshold_map,
            errors="coerce"
        )
    )

    result["early_review_evaluable"] = (
        result["gestational_age_weeks"].notna()
        & result["early_review_threshold_weeks"].notna()
    )

    result["early_review_flag"] = False

    evaluable = result["early_review_evaluable"]

    result.loc[evaluable, "early_review_flag"] = (
        result.loc[evaluable, "gestational_age_weeks"]
        <
        result.loc[evaluable, "early_review_threshold_weeks"]
    )

    return result

def run_pipeline():

    OUTPUT_DIR.mkdir(
        parents=True,
        exist_ok=True
    )

    print("\nORIGIN MEDICAL DATA PIPELINE")
    print("=" * 50)

    # 1. Check input files

    if not STUDIES_FILE.is_file():
        raise FileNotFoundError(STUDIES_FILE)

    if not BIOMETRY_FILE.is_file():
        raise FileNotFoundError(BIOMETRY_FILE)

    # 2. Read original data as strings

    studies_raw = pd.read_csv(
        STUDIES_FILE,
        dtype="string"
    )

    biometry_raw = pd.read_csv(
        BIOMETRY_FILE,
        dtype="string"
    )

    validate_columns(
        studies_raw,
        STUDY_REQUIRED_COLUMNS,
        STUDIES_FILE.name
    )

    validate_columns(
        biometry_raw,
        BIOMETRY_REQUIRED_COLUMNS,
        BIOMETRY_FILE.name
    )

    print("Original patient study rows:", len(studies_raw))
    print("Original biometry rows:", len(biometry_raw))

    # 3. Clean both datasets

    studies_clean = clean_studies(studies_raw)

    biometry_clean = clean_biometry(biometry_raw)

    studies_clean.to_csv(
        OUTPUT_DIR / "studies_cleaned_all_rows.csv",
        index=False
    )

    biometry_clean.to_csv(
        OUTPUT_DIR / "biometry_cleaned_all_rows.csv",
        index=False
    )

    # 4. Remove exact duplicate study rows

    duplicate_mask = studies_raw.duplicated(
        keep="first"
    )

    exact_duplicates = studies_clean.loc[
        duplicate_mask
    ].copy()

    studies = studies_clean.loc[
        ~duplicate_mask
    ].copy()

    exact_duplicates.to_csv(
        OUTPUT_DIR / "exact_duplicate_study_rows_removed.csv",
        index=False
    )

    print("\nExact duplicate study rows removed:", len(exact_duplicates))

    # 5. Detect conflicting repeated study IDs

    repeated_ids = studies[
        studies["study_id_clean"].notna()
        & studies["study_id_clean"].duplicated(
            keep=False
        )
    ].sort_values("study_id_clean")

    repeated_ids.to_csv(
        OUTPUT_DIR / "nonidentical_repeated_study_ids.csv",
        index=False
    )

    if not repeated_ids.empty:
        raise ValueError(
            "Non-identical patient study rows share a normalized "
            "study ID. Review "
            "outputs/nonidentical_repeated_study_ids.csv."
        )

    # 6. Identify missing join keys

    studies_without_key = studies[
        studies["study_id_clean"].isna()
    ]

    biometry_without_key = biometry_clean[
        biometry_clean["study_id_clean"].isna()
    ]

    studies_without_key.to_csv(
        OUTPUT_DIR / "studies_missing_join_key.csv",
        index=False
    )

    biometry_without_key.to_csv(
        OUTPUT_DIR / "biometry_missing_join_key.csv",
        index=False
    )

    studies_with_key = studies[
        studies["study_id_clean"].notna()
    ].copy()

    biometry_with_key = biometry_clean[
        biometry_clean["study_id_clean"].notna()
    ].copy()

    # 7. Left join with one-to-many validation

    biometry_for_join = biometry_with_key.drop(
        columns=["study_id"]
    )

    analysis_ready = studies.merge(
        biometry_for_join,
        on="study_id_clean",
        how="left",
        validate="one_to_many",
        indicator="biometry_match"
    )

    analysis_ready.to_csv(
        OUTPUT_DIR / "analysis_ready.csv",
        index=False
    )

    # 8. Join audit

    study_keys = set(
        studies_with_key["study_id_clean"]
    )

    biometry_keys = set(
        biometry_with_key["study_id_clean"]
    )

    unmatched_studies = studies[
        studies["study_id_clean"].isna()
        | ~studies["study_id_clean"].isin(biometry_keys)
    ]

    unmatched_biometry = biometry_clean[
        biometry_clean["study_id_clean"].isna()
        | ~biometry_clean["study_id_clean"].isin(study_keys)
    ]

    unmatched_studies.to_csv(
        OUTPUT_DIR / "unmatched_patient_studies.csv",
        index=False
    )

    unmatched_biometry.to_csv(
        OUTPUT_DIR / "unmatched_biometry_rows.csv",
        index=False
    )

    join_audit = pd.DataFrame([
        ("Original patient study rows", len(studies_raw)),
        ("Exact duplicate study rows removed", len(exact_duplicates)),
        ("Study rows after deduplication", len(studies)),
        ("Original biometry rows", len(biometry_clean)),
        ("Unique study join keys", studies_with_key["study_id_clean"].nunique()),
        ("Unique biometry join keys", biometry_with_key["study_id_clean"].nunique()),
        ("Unmatched patient studies", len(unmatched_studies)),
        ("Unmatched biometry rows", len(unmatched_biometry)),
        ("Final analysis-ready rows", len(analysis_ready)),
        ("Studies missing join keys", len(studies_without_key)),
        ("Biometry rows missing join keys", len(biometry_without_key))
    ], columns=["check", "count"])

    join_audit.to_csv(
        OUTPUT_DIR / "join_audit.csv",
        index=False
    )

    # 9. Core-data completeness by clinic
    # Calculate using one row per study, not joined rows.

    biometry_counts = (
        biometry_with_key
        .groupby("study_id_clean")
        .size()
    )

    studies["biometry_record_count"] = (
        studies["study_id_clean"]
        .map(biometry_counts)
        .fillna(0)
        .astype(int)
    )

    studies["has_biometry"] = (
        studies["biometry_record_count"] > 0
    )

    studies["core_fields_present"] = (
        studies[CORE_FIELDS].notna().sum(axis=1)
    )

    studies["core_data_completeness_pct"] = (
        studies["core_fields_present"]
        / len(CORE_FIELDS)
        * 100
    )

    # 10. Restore original clinic-specific early-review logic

    studies = apply_early_review_flag(studies)

    # 11. Generate clinic summary

    clinic_summary = build_clinic_summary(
        studies
    )

    clinic_summary.to_csv(
        OUTPUT_DIR / "clinic_summary.csv",
        index=False
    )

    save_clinic_chart(
        clinic_summary,
        OUTPUT_DIR / "clinic_summary.png"
    )

    # 12. Data-quality issue report

    issues = []

    add_issue(
        issues,
        studies,
        studies["gestational_age_weeks"].isna(),
        "gestational_age_review",
        "gestational_age_at_scan",
        "Missing, unsupported or out-of-range gestational age."
    )

    add_issue(
        issues,
        studies,
        studies["risk_flag_clean"].isna(),
        "risk_flag_review",
        "risk_flag",
        "Missing or unrecognized risk category."
    )

    add_issue(
        issues,
        studies,
        studies["outcome_clean"].isna(),
        "outcome_review",
        "outcome",
        "Missing or unrecognized outcome."
    )

    add_issue(
        issues,
        studies,
        studies["notes_status"].eq("Invalid JSON"),
        "invalid_notes_json",
        "notes",
        "Invalid JSON. Original notes are retained."
    )

    add_issue(
        issues,
        studies,
        studies["maternal_age_review_flag"],
        "maternal_age_review",
        "maternal_age",
        "Outside the broad review range of 12 to 55."
    )

    add_issue(
        issues,
        studies,
        studies["birth_weight_unit_review_flag"],
        "birth_weight_unit_review",
        "birth_weight_g",
        "Possible unit inconsistency. No conversion applied."
    )

    add_issue(
        issues,
        studies,
        ~studies["early_review_evaluable"],
        "early_review_not_evaluable",
        "gestational_age_at_scan/clinic_id",
        "Missing gestational age or unknown clinic threshold."
    )

    if issues:

        quality_issues = pd.concat(
            issues,
            ignore_index=True,
            sort=False
        )

    else:

        quality_issues = pd.DataFrame()

    quality_issues.to_csv(
        OUTPUT_DIR / "data_quality_issues.csv",
        index=False
    )

    quality_summary = (
        quality_issues.groupby("issue_type")
        .size()
        .reset_index(name="record_count")
    )

    quality_summary.to_csv(
        OUTPUT_DIR / "data_quality_summary.csv",
        index=False
    )

    # 13. Save execution metadata

    metadata = {
        "patient_study_input_rows": int(len(studies_raw)),
        "biometry_input_rows": int(len(biometry_raw)),
        "exact_duplicate_study_rows_removed": int(len(exact_duplicates)),
        "patient_studies_after_deduplication": int(len(studies)),
        "biometry_rows_retained": int(len(biometry_clean)),
        "analysis_ready_rows": int(len(analysis_ready)),
        "unmatched_patient_studies": int(len(unmatched_studies)),
        "unmatched_biometry_rows": int(len(unmatched_biometry)),
        "data_quality_issue_rows": int(len(quality_issues)),
        "early_review_flagged_studies": int(studies["early_review_flag"].sum()),
        "early_review_evaluable_studies": int(studies["early_review_evaluable"].sum()),
        "early_review_not_evaluable_studies": int((~studies["early_review_evaluable"]).sum()),
        "additional_metric": "Core data completeness and early-review summary by clinic",
        "assumptions": [
            "Only exact duplicate patient-study rows are removed.",
            "Conflicting normalized study IDs stop the pipeline.",
            "Multiple biometry records per study are retained.",
            "A left join preserves patient studies without biometry.",
            "Missing clinical values are not imputed.",
            "Birth-weight units are not automatically converted.",
            "Binary-like risk values are not interpreted without a data dictionary.",
            "Unknown gestational age or clinic threshold is not evaluable."
        ]
    }

    with open(
        OUTPUT_DIR / "run_metadata.json",
        "w",
        encoding="utf-8"
    ) as file:

        json.dump(
            metadata,
            file,
            indent=4
        )

    # 14. Final terminal report

    print("\nPIPELINE COMPLETED SUCCESSFULLY")
    print("=" * 50)

    for key, value in metadata.items():

        if isinstance(value, (int, float)):
            print(f"{key}: {value}")

    print("\nAll pipeline outputs saved successfully.")

    return analysis_ready, clinic_summary, quality_issues

def main():
    run_pipeline()

if __name__ == "__main__":
    main()