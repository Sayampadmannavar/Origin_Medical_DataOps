
import pandas as pd
import pytest

from src.data_cleaning import (
    normalize_gestational_age,
    normalize_study_id,
    parse_notes,
    notes_status,
    parse_scan_date,
    is_ambiguous_scan_date,
    clean_studies,
    normalize_risk_flag,
    normalize_binary_risk_flag,
    risk_flag_status,
    has_risk_flag_value,
    clean_biometry,
)

from src.pipeline import (
    apply_early_review_flags,
    merge_studies_with_biometry,
    split_exact_duplicate_studies,
    build_quality_summary,
    create_quality_issues,
    run_pipeline,
)

from src.reporting import build_clinic_summary
from src.data_validation import validate_columns
import src.pipeline as pipeline_module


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
    assert notes_status("{bad json") == "Malformed JSON"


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


def test_ambiguous_scan_date_detection():
    assert is_ambiguous_scan_date("03/05/2024") is True
    assert is_ambiguous_scan_date("12/11/2024") is True
    assert is_ambiguous_scan_date("05/05/2024") is False


def test_unambiguous_scan_date_detection():
    assert is_ambiguous_scan_date("15/05/2024") is False
    assert is_ambiguous_scan_date("05/15/2024") is False
    assert is_ambiguous_scan_date("2024-05-15") is False


def test_clean_studies_creates_ambiguous_date_flag():
    source = pd.DataFrame({
        "study_id": ["STU-001", "STU-002"],
        "patient_id": ["P1", "P2"],
        "clinic_id": ["CLN-01", "CLN-01"],
        "scan_date": ["03/05/2024", "2024-05-15"],
        "gestational_age_at_scan": ["24 weeks", "25 weeks"],
        "maternal_age": ["30", "29"],
        "risk_flag": ["High", "Low"],
        "birth_weight_g": ["3000", "3100"],
        "outcome": ["Live Birth", "Live Birth"],
        "notes": ["", ""],
    })

    result = clean_studies(source)

    assert result["scan_date_ambiguous_format_flag"].tolist() == [
        True,
        False,
    ]

    # Existing MM/DD/YYYY assumption remains unchanged.
    assert result.loc[0, "scan_date_parsed"] == pd.Timestamp(
        "2024-03-05"
    )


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


def test_join_uses_clear_source_row_column_names():
    studies = pd.DataFrame({
        "study_id_clean": ["STU-001"],
        "study_source_row_number": [7],
        "patient_id": ["P1"],
    })

    biometry = pd.DataFrame({
        "study_id": ["STU-001"],
        "study_id_clean": ["STU-001"],
        "biometry_source_row_number": [3],
        "bpd_mm_numeric": [120.0],
    })

    result = merge_studies_with_biometry(
        studies,
        biometry,
    )

    assert "study_source_row_number" in result.columns
    assert "biometry_source_row_number" in result.columns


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
        "risk_flag_value_present": [True, True],
        "risk_flag_status": [
            "Explicit clinical category",
            "Explicit clinical category",
        ],
        "has_biometry": [True, False],
        "biometry_record_count": [2, 0],
        "early_review_evaluable": [True, True],
        "early_review_flag": [False, False],
    })

    result = build_clinic_summary(frame)

    assert result.loc[0, "total_studies"] == 2
    assert result.loc[0, "studies_with_biometry"] == 1
    assert result.loc[0, "total_biometry_records"] == 2
    assert result.loc[0, "explicit_high_risk_label_studies"] == 1


def test_empty_clinic_summary():
    result = build_clinic_summary(
        pd.DataFrame()
    )

    assert result.empty


# --------------------------------------------------
# 10. Risk flag handling tests
# --------------------------------------------------

def test_explicit_risk_categories_are_normalized():
    assert normalize_risk_flag("HIGH") == "High"
    assert normalize_risk_flag("low") == "Low"
    assert normalize_risk_flag("Normal") == "Normal"


def test_yes_no_values_are_not_clinical_risk_categories():
    assert pd.isna(normalize_risk_flag("Yes"))
    assert pd.isna(normalize_risk_flag("No"))

    assert normalize_binary_risk_flag("Yes") == "Yes"
    assert normalize_binary_risk_flag("N") == "No"


def test_numeric_risk_codes_are_not_assigned_clinical_meaning():
    assert pd.isna(normalize_risk_flag(1))
    assert pd.isna(normalize_risk_flag(0))
    assert pd.isna(normalize_binary_risk_flag(1))
    assert pd.isna(normalize_binary_risk_flag(0))

    assert risk_flag_status(1) == "Numeric code - mapping required"
    assert risk_flag_status(0) == "Numeric code - mapping required"


def test_risk_flag_status_classification():
    assert risk_flag_status("High") == "Explicit clinical category"
    assert risk_flag_status("Yes") == "Binary yes/no - meaning unverified"
    assert risk_flag_status("Unknown") == "Unrecognized"
    assert risk_flag_status(None) == "Missing"


def test_risk_flag_value_presence():
    assert has_risk_flag_value("Yes") is True
    assert has_risk_flag_value(0) is True
    assert has_risk_flag_value("") is False
    assert has_risk_flag_value(None) is False


# --------------------------------------------------
# 11. Notes classification tests
# --------------------------------------------------

def test_plain_text_notes_are_not_malformed_json():
    assert notes_status("Patient reported headache") == "Plain text"


def test_malformed_json_notes_are_identified():
    assert notes_status('{"symptom":') == "Malformed JSON"


def test_valid_non_object_json_is_identified():
    assert notes_status('["headache", "fever"]') == "Valid JSON, not object"


def test_valid_json_object_is_identified():
    assert notes_status('{"symptom": "headache"}') == "Valid JSON object"


def test_parse_notes_rejects_non_object_json():
    assert parse_notes('["headache"]') == {}
    assert parse_notes('"plain text"') == {}


# --------------------------------------------------
# 12. Risk completeness reporting test
# --------------------------------------------------

def test_false_risk_presence_counts_as_missing_for_completeness():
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
        "risk_flag_value_present": [False, True],
        "risk_flag_status": [
            "Missing",
            "Explicit clinical category",
        ],
        "has_biometry": [True, True],
        "biometry_record_count": [1, 1],
        "early_review_evaluable": [True, True],
        "early_review_flag": [False, False],
    })

    result = build_clinic_summary(frame)

    assert result.loc[
        0, "core_data_completeness_pct"
    ] == pytest.approx(90.0)


# --------------------------------------------------
# 13. Quality issue traceability test
# --------------------------------------------------

def test_quality_issue_preserves_original_source_details():
    studies = pd.DataFrame({
        "source_row_number": [7],
        "study_id": ["STU-TEST"],
        "study_id_clean": ["STU-TEST"],
        "patient_id": [None],
        "clinic_id": ["CLN-01"],
        "risk_flag": ["High"],
        "gestational_age_weeks": [24.0],
        "scan_date_parsed": [pd.Timestamp("2024-01-01")],
        "risk_flag_status": ["Explicit clinical category"],
        "outcome_clean": ["live birth"],
        "notes_status": ["Plain text"],
        "maternal_age_review_flag": [False],
        "birth_weight_unit_review_flag": [False],
        "early_review_evaluable": [True],
    })

    biometry = pd.DataFrame({
        "source_row_number": [3],
        "study_id": ["STU-TEST"],
        "study_id_clean": ["STU-TEST"],
        "image_path": ["image1.png"],
        "bpd_mm_numeric": [60.0],
        "hc_mm_numeric": [220.0],
        "ac_mm_numeric": [190.0],
        "fl_mm_numeric": [42.0],
    })

    result = create_quality_issues(studies, biometry)

    issue = result.loc[
        result["issue_type"] == "patient_id_missing"
    ].iloc[0]

    assert issue["source_dataset"] == "patient_studies"
    assert issue["source_row_number"] == 7
    assert issue["study_id"] == "STU-TEST"
    assert issue["study_id_clean"] == "STU-TEST"
    assert pd.isna(issue["patient_id"])
    assert issue["clinic_id"] == "CLN-01"
    assert issue["issue_type"] == "patient_id_missing"
    assert issue["source_column"] == "patient_id"
    assert pd.isna(issue["raw_value"])
    assert issue["issue_detail"] == "Patient identifier is missing."


# --------------------------------------------------
# 14. Measurement consistency and input validation
# --------------------------------------------------

def test_ac_hc_scale_anomaly_is_flagged_without_changing_raw_values():
    source = pd.DataFrame({
        "study_id": ["STU-001"],
        "bpd_mm": [60.0],
        "hc_mm": [220.0],
        "ac_mm": [66.0],
        "fl_mm": [40.0],
        "device_manufacturer": ["Philips"],
        "sonographer_id": ["SG-01"],
        "image_path": ["image.png"],
    })

    result = clean_biometry(source)

    assert float(result.loc[0, "ac_mm"]) == pytest.approx(66.0)
    assert result.loc[0, "ac_hc_ratio"] == pytest.approx(0.3)
    assert bool(result.loc[0, "ac_hc_ratio_review_flag"]) is True


def test_ac_hc_ratio_inside_broad_engineering_band_is_not_flagged():
    source = pd.DataFrame({
        "study_id": ["STU-002"],
        "bpd_mm": [60.0],
        "hc_mm": [220.0],
        "ac_mm": [198.0],
        "fl_mm": [40.0],
        "device_manufacturer": ["Philips"],
        "sonographer_id": ["SG-01"],
        "image_path": ["image.png"],
    })

    result = clean_biometry(source)

    assert result.loc[0, "ac_hc_ratio"] == pytest.approx(0.9)
    assert bool(result.loc[0, "ac_hc_ratio_review_flag"]) is False


def test_required_column_validation_fails_clearly():
    frame = pd.DataFrame({"study_id": ["STU-001"]})

    with pytest.raises(ValueError, match="missing required columns"):
        validate_columns(
            frame,
            ["study_id", "patient_id", "clinic_id"],
            "patient_studies.csv",
        )


# --------------------------------------------------
# 15. Full pipeline integration test
# --------------------------------------------------

def test_full_pipeline_outputs_reconcile(tmp_path, monkeypatch):
    from pathlib import Path
    import shutil

    project_data = Path(__file__).resolve().parents[1] / "data"

    studies_copy = tmp_path / "patient_studies.csv"
    biometry_copy = tmp_path / "fetal_biometry.csv"
    shutil.copy2(project_data / "patient_studies.csv", studies_copy)
    shutil.copy2(project_data / "fetal_biometry.csv", biometry_copy)

    output_dir = tmp_path / "outputs"

    monkeypatch.setattr(pipeline_module, "STUDIES_FILE", studies_copy)
    monkeypatch.setattr(pipeline_module, "BIOMETRY_FILE", biometry_copy)
    monkeypatch.setattr(pipeline_module, "OUTPUT_DIR", output_dir)

    analysis, clinic_summary, quality = run_pipeline()

    assert len(analysis) == 458
    assert len(clinic_summary) == 7

    assert (output_dir / "analysis_ready.csv").exists()
    assert (output_dir / "clinic_summary.csv").exists()
    assert (output_dir / "join_audit.csv").exists()
    assert (output_dir / "ac_hc_measurement_review.csv").exists()
    assert (output_dir / "data_quality_issues.csv").exists()
    assert (output_dir / "data_quality_summary.csv").exists()
    assert (output_dir / "run_metadata.json").exists()

    assert len(
        pd.read_csv(output_dir / "ac_hc_measurement_review.csv")
    ) == 438

    audit = (
        pd.read_csv(output_dir / "join_audit.csv")
        .set_index("check")["count"]
    )

    assert audit["Studies after deduplication"] == 450
    assert audit["Biometry rows retained"] == 438
    assert audit["Unmatched patient studies"] == 20
    assert audit["Unmatched biometry rows"] == 0
    assert audit["Ambiguous scan dates requiring confirmation"] == len(
    quality.loc[
        quality["issue_type"] == "ambiguous_scan_date_format"
    ]
)

    # Verify source row identifiers are clearly named after the join.
    assert "study_source_row_number" in analysis.columns
    assert "biometry_source_row_number" in analysis.columns

    ac_issues = quality.loc[
        quality["issue_type"] == "ac_hc_scale_or_definition_review"
    ]

    assert len(ac_issues) == 438
    assert ac_issues["ac_hc_ratio"].notna().all()

    # Verify ambiguous date issues are present and traceable.
    date_issues = quality.loc[
        quality["issue_type"] == "ambiguous_scan_date_format"
    ]

    assert len(date_issues) == 30
    assert date_issues["source_row_number"].notna().all()
    assert date_issues["raw_value"].notna().all()

    # Verify missing birth weights are separately represented.
    birth_weight_issues = quality.loc[
        quality["issue_type"] == "birth_weight_missing"
    ]

    assert len(birth_weight_issues) > 0
    assert birth_weight_issues["source_row_number"].notna().all()
