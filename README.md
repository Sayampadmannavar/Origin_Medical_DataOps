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
- Calculates an AC/HC ratio as a cross-field engineering screen and flags ratios outside a broad 0.5-1.5 review band. This is NOT a clinical reference range or diagnosis. Original measurements are preserved; no automatic unit conversion is performed.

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
- AC/HC scale/definition anomaly screening and end-to-end pipeline reconciliation.
- Required-column validation failure handling.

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

The test suite contains 42 tests, including unit tests for cleaning and validation plus an end-to-end integration test. Run `python -m pytest -v` to execute them in the current environment.

## Output Files

The pipeline generates outputs including:

| Output | Purpose |
|---|---|
| `analysis_ready.csv` | Integrated analysis-ready dataset |
| `biometry_cleaned_all_rows.csv` | Cleaned biometry records, derived AC/HC ratio and review flag |
| `ac_hc_measurement_review.csv` | Source-traceable extract of records requiring AC/HC scale or field-definition review |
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
- AC/HC ratio screening uses a broad engineering review band (0.5-1.5) only to detect potential scale, unit, or field-definition problems. It is not a validated obstetric reference interval. The supplied data has a systematic AC/HC pattern below this band; all affected rows are flagged for review. The source field definition and unit must be confirmed with the clinical data owner before any conversion or correction.
- The five core completeness fields are patient ID, parsed scan date, gestational age, maternal age, and risk-flag value presence. Completeness measures whether a value was supplied; it does not certify clinical validity.

## Clinical Data Quality Decisions

See [`clinical_data_quality_decisions.md`](clinical_data_quality_decisions.md) for the AC/HC systematic-pattern investigation, conservative handling decisions, and required source-system follow-up.

## Project Objective

To demonstrate reliable clinical data engineering practices through reproducible data cleaning, validation, dataset integration, quality monitoring, auditability, and automated testing.

