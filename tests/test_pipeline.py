
import pandas as pd
import pytest

from src.data_cleaning import (
    normalize_gestational_age,
    normalize_study_id,
    parse_notes,
    notes_status
)

from src.pipeline import apply_early_review_flag

def test_gestational_age_weeks_days():

    result = normalize_gestational_age("24w3d")

    assert result == pytest.approx(24 + 3 / 7)

def test_gestational_age_invalid_range():

    assert pd.isna(
        normalize_gestational_age("24w8d")
    )

    assert pd.isna(
        normalize_gestational_age("148")
    )

def test_study_id_normalization():

    assert normalize_study_id(
        " stu00013 "
    ) == "STU-00013"

    assert normalize_study_id(
        "stu-00013"
    ) == "STU-00013"

def test_invalid_json_is_safe():

    assert parse_notes(
        "{bad json"
    ) == {}

    assert notes_status(
        "{bad json"
    ) == "Invalid JSON"

def test_early_review_flags_and_unknowns():

    frame = pd.DataFrame({
        "clinic_id": [
            "CLN-01",
            "CLN-01",
            "UNKNOWN"
        ],
        "gestational_age_weeks": [
            17.5,
            19.0,
            16.0
        ]
    })

    result = apply_early_review_flag(
        frame,
        {"CLN-01": 18}
    )

    assert result["early_review_flag"].tolist() == [
        True,
        False,
        False
    ]

    assert result["early_review_evaluable"].tolist() == [
        True,
        True,
        False
    ]

def test_missing_gestational_age_not_evaluable():

    frame = pd.DataFrame({
        "clinic_id": ["CLN-02"],
        "gestational_age_weeks": [float("nan")]
    })

    result = apply_early_review_flag(
        frame,
        {"CLN-02": 20}
    )

    assert not bool(
        result.loc[0, "early_review_evaluable"]
    )

    assert not bool(
        result.loc[0, "early_review_flag"]
    )