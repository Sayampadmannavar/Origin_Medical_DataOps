# Origin Medical — Clinical Data Operations Pipeline

## Project Overview

This project implements a Python-based clinical data operations pipeline for cleaning, validating, integrating, and analyzing fetal ultrasound study data.

It processes two datasets:

- `patient_studies.csv` — patient, clinic, scan, gestational age, risk, outcome, and clinical notes information.
- `fetal_biometry.csv` — ultrasound biometric measurements, device manufacturer, sonographer, and image-path information.

The objective is to transform raw clinical datasets into structured, analysis-ready outputs while identifying data-quality issues and preserving an audit trail.

## Key Features

### 1. Data Cleaning and Standardization

- Normalizes study identifiers.
- Converts gestational age values into numeric weeks.
- Parses scan dates into standardized date values.
- Converts numeric fields into appropriate data types.
- Standardizes risk, outcome, and device manufacturer values.
- Parses clinical notes safely as JSON.
- Records parsing and data-quality statuses instead of silently discarding problematic values.

### 2. Data Validation

- Checks required columns in both datasets.
- Identifies missing and invalid values.
- Detects duplicate study records.
- Identifies missing study identifiers and image paths.
- Checks biometric measurements for missing, non-numeric, or non-positive values.

### 3. Dataset Integration

- Integrates patient study records with fetal biometry records.
- Uses normalized study identifiers for matching.
- Preserves patient study records even when a matching biometry record is unavailable.
- Supports multiple biometry records associated with a study.
- Produces unmatched-record and join-audit reports.

### 4. Data Quality Reporting

Generates structured reports containing:

- Data-quality issue details.
- Issue counts by category.
- Source dataset and source row information.
- Clinic-level summaries.
- Pipeline execution metadata.

### 5. Early Review Flagging

Applies configurable clinic-specific gestational-age thresholds to identify records requiring early review.

These flags are operational data-review indicators and are not clinical diagnoses or medical recommendations.

### 6. Automated Testing

The project includes automated tests using `pytest` to validate:

- Gestational-age parsing.
- Study ID normalization.
- JSON notes handling.
- Scan-date parsing.
- Early-review flagging.
- Dataset joining.
- Duplicate handling.
- Data-quality summaries.
- Clinic-level reporting.

## Project Structure

```text
Origin_Medical_DataOps/
│
├── data/
│   ├── patient_studies.csv
│   └── fetal_biometry.csv
│
├── src/
│   ├── __init__.py
│   ├── config.py
│   ├── data_cleaning.py
│   ├── data_validation.py
│   ├── pipeline.py
│   └── reporting.py
│
├── tests/
│   └── test_pipeline.py
│
├── outputs/
│
├── requirements.txt
├── README.md
└── .gitignore
```

## Technologies Used

- Python
- Pandas
- NumPy
- Matplotlib
- Pytest
- JSON
- pathlib

## Installation and Setup

### 1. Clone the repository

```bash
git clone https://github.com/Sayampadmannavar/Origin_Medical_DataOps.git
cd Origin_Medical_DataOps
```

### 2. Create a virtual environment

```bash
python -m venv .venv
```

### 3. Activate the virtual environment

**Windows PowerShell:**

```powershell
.\.venv\Scripts\Activate.ps1
```

### 4. Install dependencies

```bash
pip install -r requirements.txt
```

## Running the Project

Run the data-cleaning module:

```bash
python -m src.data_cleaning
```

Run the complete pipeline:

```bash
python -m src.pipeline
```

The pipeline generates cleaned datasets, integrated analysis data, data-quality reports, join audits, clinic summaries, and execution metadata in the `outputs/` directory.

## Running Automated Tests

Execute:

```bash
python -m pytest -v
```

The current test suite contains 22 tests, all of which passed in the development environment.

## Output Files

The pipeline generates outputs including:

| Output | Purpose |
|---|---|
| `analysis_ready.csv` | Integrated analysis-ready dataset |
| `biometry_cleaned_all_rows.csv` | Cleaned biometry records |
| `data_quality_issues.csv` | Record-level quality issues |
| `data_quality_summary.csv` | Aggregated quality issue counts |
| `join_audit.csv` | Dataset integration audit |
| `clinic_summary.csv` | Clinic-level metrics |
| `clinic_summary.png` | Clinic-level visualization |
| `run_metadata.json` | Pipeline execution metadata |

## Data Handling and Limitations

- Original input CSV files are retained; cleaning operations create standardized fields and derived outputs.
- Missing or invalid values are identified and reported rather than automatically treated as valid observations.
- Study identifiers are normalized before joining.
- Date interpretation follows the parsing rules implemented in the cleaning module. Ambiguous date formats should be reviewed against the source-system convention.
- Configured early-review thresholds are data-processing rules, not substitutes for clinical validation.

## Project Objective

To demonstrate reliable clinical data engineering practices through reproducible data cleaning, validation, dataset integration, quality monitoring, auditability, and automated testing.
