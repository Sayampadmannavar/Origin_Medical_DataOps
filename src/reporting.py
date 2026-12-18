
"""Clinic-level reporting and visualization."""

import matplotlib
matplotlib.use("Agg")

import matplotlib.pyplot as plt
import pandas as pd

from src.config import CORE_FIELDS


def build_clinic_summary(studies):
    """
    Build clinic-level metrics from one row per patient study.

    This avoids inflating study counts when a study has
    multiple fetal-biometry records.
    """

    if studies.empty:
        return pd.DataFrame(
            columns=[
                "clinic_id",
                "total_studies",
                "studies_with_biometry",
                "total_biometry_records",
                "mean_gestational_age_weeks",
                "explicit_high_risk_label_studies",
                "binary_risk_values_requiring_definition",
                "numeric_risk_codes_requiring_mapping",
                "unrecognized_risk_flag_studies",
                "core_data_completeness_pct",
                "early_review_evaluable_studies",
                "early_review_flagged_studies",
                "studies_without_biometry",
                "early_review_not_evaluable",
                "early_review_flag_pct_of_evaluable",
            ]
        )

    missing_fields = [
        column for column in CORE_FIELDS
        if column not in studies.columns
    ]

    if missing_fields:
        raise ValueError(
            f"Missing core fields required for reporting: {missing_fields}"
        )

    required_metrics = [
        "has_biometry",
        "biometry_record_count",
        "early_review_evaluable",
        "early_review_flag",
        "gestational_age_weeks",
        "risk_flag_clean",
        "risk_flag_status",
    ]

    missing_metrics = [
        column for column in required_metrics
        if column not in studies.columns
    ]

    if missing_metrics:
        raise ValueError(
            f"Missing reporting columns: {missing_metrics}"
        )

    frame = studies.copy()

    # Calculate completeness for each individual study.
    # Most core fields are present when non-null. The risk-field helper
    # is Boolean, so False must count as "not supplied" rather than as
    # a populated value merely because False is non-null.
    core_presence = frame[CORE_FIELDS].notna().copy()

    if "risk_flag_value_present" in CORE_FIELDS:
        core_presence["risk_flag_value_present"] = (
            frame["risk_flag_value_present"].fillna(False).astype(bool)
        )

    frame["core_fields_present"] = core_presence.sum(axis=1)

    frame["core_data_completeness_pct"] = (
        frame["core_fields_present"]
        / len(CORE_FIELDS)
        * 100
    )

    summary = (
        frame.groupby("clinic_id", dropna=False)
        .agg(
            total_studies=("study_id_clean", "size"),
            studies_with_biometry=("has_biometry", "sum"),
            total_biometry_records=("biometry_record_count", "sum"),
            mean_gestational_age_weeks=(
                "gestational_age_weeks", "mean"
            ),
            explicit_high_risk_label_studies=(
                "risk_flag_clean",
                lambda values: int(values.eq("High").sum()),
            ),
            binary_risk_values_requiring_definition=(
                "risk_flag_status",
                lambda values: int(
                    values.eq("Binary yes/no - meaning unverified").sum()
                ),
            ),
            numeric_risk_codes_requiring_mapping=(
                "risk_flag_status",
                lambda values: int(
                    values.eq("Numeric code - mapping required").sum()
                ),
            ),
            unrecognized_risk_flag_studies=(
                "risk_flag_status",
                lambda values: int(values.eq("Unrecognized").sum()),
            ),
            core_data_completeness_pct=(
                "core_data_completeness_pct", "mean"
            ),
            early_review_evaluable_studies=(
                "early_review_evaluable", "sum"
            ),
            early_review_flagged_studies=(
                "early_review_flag", "sum"
            ),
        )
        .reset_index()
    )

    summary["studies_without_biometry"] = (
        summary["total_studies"]
        - summary["studies_with_biometry"]
    )

    summary["early_review_not_evaluable"] = (
        summary["total_studies"]
        - summary["early_review_evaluable_studies"]
    )

    denominator = (
        summary["early_review_evaluable_studies"]
        .replace(0, float("nan"))
    )

    summary["early_review_flag_pct_of_evaluable"] = (
        summary["early_review_flagged_studies"]
        / denominator
        * 100
    )

    return summary


def plot_clinic_summary(summary, output_path):
    """Create a horizontal bar chart of clinic data completeness."""

    if summary.empty:
        return

    plot_data = summary.sort_values(
        "core_data_completeness_pct",
        ascending=True,
    ).copy()

    clinic_labels = (
        plot_data["clinic_id"]
        .fillna("Unknown clinic")
        .astype(str)
    )

    fig, ax = plt.subplots(
        figsize=(10, max(4, len(plot_data) * 0.65))
    )

    bars = ax.barh(
        clinic_labels,
        plot_data["core_data_completeness_pct"],
    )

    ax.bar_label(
        bars,
        fmt="%.1f%%",
        padding=4,
    )

    ax.set_xlabel("Core data completeness (%)")
    ax.set_ylabel("Clinic")
    ax.set_title("Core Data Completeness by Clinic")
    ax.set_xlim(0, 110)

    ax.grid(
        axis="x",
        linestyle="--",
        alpha=0.3,
    )

    ax.set_axisbelow(True)

    fig.tight_layout()

    fig.savefig(
        output_path,
        dpi=150,
        bbox_inches="tight",
    )

    plt.close(fig)
