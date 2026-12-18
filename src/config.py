from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]

DATA_DIR = PROJECT_ROOT / "data"
OUTPUT_DIR = PROJECT_ROOT / "outputs"

STUDIES_FILE = DATA_DIR / "patient_studies.csv"
BIOMETRY_FILE = DATA_DIR / "fetal_biometry.csv"

STUDY_REQUIRED_COLUMNS = [
    "study_id",
    "patient_id",
    "clinic_id",
    "scan_date",
    "gestational_age_at_scan",
    "maternal_age",
    "risk_flag",
    "birth_weight_g",
    "outcome",
    "notes"
]

BIOMETRY_REQUIRED_COLUMNS = [
    "study_id",
    "bpd_mm",
    "hc_mm",
    "ac_mm",
    "fl_mm",
    "device_manufacturer",
    "sonographer_id",
    "image_path"
]

# Original clinic-specific operational thresholds.
CLINIC_THRESHOLDS = {
    "CLN-01": 18,
    "CLN-02": 20,
    "CLN-03": 18,
    "CLN-04": 22,
    "CLN-05": 20,
    "CLN-06": 18,
    "CLN-07": 20
}

# Fields used to calculate study-level core-data completeness.
# Use the parsed scan date, not the original raw string.
CORE_FIELDS = [
    "patient_id",
    "scan_date_parsed",
    "gestational_age_weeks",
    "maternal_age_numeric",
    # Completeness measures whether a value was supplied, not whether
    # its clinical meaning has been validated.
    "risk_flag_value_present"
]


# Broad engineering screening bounds for AC/HC consistency. These are NOT
# clinical reference ranges and must be confirmed by a clinical data owner.
# They are deliberately used only to flag possible scale/unit/field issues.
AC_HC_RATIO_REVIEW_MIN = 0.5
AC_HC_RATIO_REVIEW_MAX = 1.5
