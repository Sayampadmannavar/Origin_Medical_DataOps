
import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
import pandas as pd

def build_clinic_summary(studies):
    """
    Generate clinic-level metrics using one row per study.
    This prevents multiple biometry records from inflating
    the number of studies.
    """

    summary = (
        studies.groupby("clinic_id", dropna=False)
        .agg(
            total_studies=("study_id_clean", "size"),

            studies_with_biometry=("has_biometry", "sum"),

            total_biometry_records=(
                "biometry_record_count", "sum"
            ),

            mean_gestational_age_weeks=(
                "gestational_age_weeks", "mean"
            ),

            high_risk_studies=(
                "risk_flag_clean",
                lambda values: values.eq("High").sum()
            ),

            core_data_completeness_pct=(
                "core_data_completeness_pct", "mean"
            ),

            early_review_evaluable_studies=(
                "early_review_evaluable", "sum"
            ),

            early_review_flagged_studies=(
                "early_review_flag", "sum"
            )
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

    summary["early_review_flag_pct_of_evaluable"] = (
        summary["early_review_flagged_studies"]
        / summary["early_review_evaluable_studies"].replace(0, pd.NA)
        * 100
    )

    return summary

def save_clinic_chart(summary, output_path):
    """
    Save a clinic-level core-data completeness chart.
    """

    if summary.empty:
        return

    plot_data = summary.sort_values(
        "core_data_completeness_pct"
    )

    labels = (
        plot_data["clinic_id"]
        .fillna("Unknown clinic")
        .astype(str)
    )

    fig, ax = plt.subplots(
        figsize=(10, max(4, len(plot_data) * 0.6))
    )

    ax.barh(
        labels,
        plot_data["core_data_completeness_pct"].fillna(0)
    )

    ax.set_xlabel("Core data completeness (%)")
    ax.set_ylabel("Clinic")
    ax.set_title("Core Data Completeness by Clinic")
    ax.set_xlim(0, 100)

    fig.tight_layout()
    fig.savefig(output_path, dpi=150)
    plt.close(fig)