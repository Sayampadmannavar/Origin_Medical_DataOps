
import pandas as pd

from src.config import (
    OUTPUT_DIR,
    STUDIES_FILE,
    BIOMETRY_FILE,
    STUDY_REQUIRED_COLUMNS,
    BIOMETRY_REQUIRED_COLUMNS
)

def validate_input_files():
    """Check that both required CSV files exist."""

    for path in [STUDIES_FILE, BIOMETRY_FILE]:

        if not path.is_file():
            raise FileNotFoundError(
                f"Required input file not found: {path}"
            )

def validate_columns(df, required_columns, filename):
    """Check whether all required columns are present."""

    missing = sorted(
        set(required_columns) - set(df.columns)
    )

    if missing:
        raise ValueError(
            f"{filename} is missing required columns: {missing}"
        )

def load_data():
    """Load original datasets without forcing type conversions."""

    validate_input_files()

    studies = pd.read_csv(
        STUDIES_FILE,
        dtype="string"
    )

    biometry = pd.read_csv(
        BIOMETRY_FILE,
        dtype="string"
    )

    validate_columns(
        studies,
        STUDY_REQUIRED_COLUMNS,
        STUDIES_FILE.name
    )

    validate_columns(
        biometry,
        BIOMETRY_REQUIRED_COLUMNS,
        BIOMETRY_FILE.name
    )

    return studies, biometry

def profile_dataset(df, dataset_name):
    """Generate a basic dataset quality profile."""

    print("\n" + "=" * 60)
    print("DATASET PROFILE:", dataset_name)
    print("=" * 60)

    print("Rows:", len(df))
    print("Columns:", len(df.columns))

    print("\nColumn names:")
    print(df.columns.tolist())

    print("\nMissing values:")

    missing = df.isna().sum()

    missing_report = pd.DataFrame({
        "column": missing.index,
        "missing_count": missing.values,
        "missing_percentage": (
            missing.values / max(len(df), 1) * 100
        ).round(2)
    })

    print(missing_report.to_string(index=False))

    print("\nExact duplicate rows:")
    print(df.duplicated().sum())

    if "study_id" in df.columns:

        duplicate_ids = (
            df["study_id"]
            .dropna()
            .value_counts()
        )

        duplicate_ids = duplicate_ids[
            duplicate_ids > 1
        ].sort_index()

    else:
        duplicate_ids = pd.Series(dtype="int64")

    print("\nRepeated study IDs:", len(duplicate_ids))

    return missing_report, duplicate_ids

def save_profile_reports(
    studies_missing,
    biometry_missing,
    studies_duplicate_ids,
    biometry_duplicate_ids
):
    """Save profiling results into outputs."""

    OUTPUT_DIR.mkdir(
        parents=True,
        exist_ok=True
    )

    studies_missing.to_csv(
        OUTPUT_DIR / "studies_missing_values.csv",
        index=False
    )

    biometry_missing.to_csv(
        OUTPUT_DIR / "biometry_missing_values.csv",
        index=False
    )

    studies_duplicate_ids.rename(
        "record_count"
    ).to_csv(
        OUTPUT_DIR / "studies_duplicate_ids.csv",
        header=True
    )

    biometry_duplicate_ids.rename(
        "record_count"
    ).to_csv(
        OUTPUT_DIR / "biometry_duplicate_ids.csv",
        header=True
    )

def main():

    studies, biometry = load_data()

    print("\nINPUT FILES VALIDATED")
    print("Patient study rows:", len(studies))
    print("Biometry rows:", len(biometry))

    studies_missing, studies_duplicates = profile_dataset(
        studies,
        "Patient Studies"
    )

    biometry_missing, biometry_duplicates = profile_dataset(
        biometry,
        "Fetal Biometry"
    )

    save_profile_reports(
        studies_missing,
        biometry_missing,
        studies_duplicates,
        biometry_duplicates
    )

    print("\nDATA VALIDATION COMPLETED SUCCESSFULLY.")

if __name__ == "__main__":
    main()