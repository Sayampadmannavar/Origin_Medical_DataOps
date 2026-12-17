# Origin Medical – Data Operations Engineering Challenge

## 1. Project Overview

This project repairs and improves a data pipeline that processes synthetic prenatal ultrasound study metadata and corresponding fetal biometry measurements.

The pipeline validates, cleans, integrates, and analyzes the supplied datasets to produce analysis-ready data, data-quality reports, and clinic-level summaries.

## 2. Project Structure

```text
Origin_Medical_DataOps/
├── data/
│   ├── patient_studies.csv
│   ├── fetal_biometry.csv
│   └── pipeline_with_bugs.py
├── src/
│   ├── __init__.py
│   ├── config.py
│   ├── data_cleaning.py
│   ├── data_validation.py
│   ├── reporting.py
│   └── pipeline.py
├── tests/
│   └── test_pipeline.py
├── outputs/
├── requirements.txt
└── README.md
```

## 3. Technologies Used

- Python 3.12
- Pandas
- NumPy
- Matplotlib
- Pytest
- JSON

## 4. Installation

Create and activate a virtual environment:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
```

Install dependencies:

```powershell
python -m pip install --upgrade pip
pip install -r requirements.txt
```

## 5. Running the Pipeline

Run input validation:

```powershell
python -m src.data_validation
```

Run data cleaning:

```powershell
python -m src.data_cleaning
```

Run the complete pipeline:

```powershell
python -m src.pipeline
```

Run automated tests:

```powershell
python -m pytest -v
```

## 6. Data Cleaning and Engineering Decisions

- Removed exact duplicate patient-study records.
- Normalized study identifiers before joining.
- Converted supported gestational-age formats into decimal weeks.
- Flagged invalid or out-of-range gestational-age values.
- Handled malformed JSON notes safely.
- Preserved missing clinical values instead of inventing replacements.
- Flagged suspicious maternal-age and ambiguous birth-weight values rather than silently modifying them.
- Preserved multiple biometry records associated with a study.
- Used a left join to retain patient studies without matching biometry records.
- Detected non-identical repeated study identifiers for review.

## 7. Pipeline Execution Results

The successful pipeline run reported:

| Metric | Result |
|---|---:|
| Original patient-study rows | 456 |
| Original biometry rows | 438 |
| Exact duplicate study rows removed | 6 |
| Patient studies after deduplication | 450 |
| Biometry rows retained | 438 |
| Final joined rows | 458 |
| Unmatched patient studies | 20 |
| Unmatched biometry rows | 0 |
| Data-quality issue rows | 769 |
| Early-review flagged studies | 67 |
| Early-review evaluable studies | 365 |
| Early-review not evaluable studies | 85 |

These figures are from the successful local execution recorded for this project.

## 8. Additional Metric and Visualization

The project includes a clinic-level core-data completeness metric and a clinic summary visualization.

It also reports early-review flags using the supplied clinic-specific operational thresholds.

These flags are intended for data review and workflow prioritization. They are not medical diagnoses or clinical recommendations.

## 9. Main Outputs

The outputs directory contains:

- `analysis_ready.csv` – integrated analysis-ready dataset.
- `studies_cleaned_all_rows.csv` – cleaned patient-study records.
- `biometry_cleaned_all_rows.csv` – cleaned biometry records.
- `clinic_summary.csv` – clinic-level summary metrics.
- `clinic_summary.png` – clinic-level visualization.
- `data_quality_issues.csv` – detailed data-quality findings.
- `data_quality_summary.csv` – summarized data-quality findings.
- `join_audit.csv` – join reconciliation report.
- `unmatched_patient_studies.csv` – unmatched patient-study records.
- `unmatched_biometry_rows.csv` – unmatched biometry records.
- `run_metadata.json` – pipeline execution metadata.

## 10. Testing

The project includes six automated tests covering:

- Gestational-age conversion.
- Invalid gestational-age handling.
- Study-ID normalization.
- Safe handling of malformed JSON.
- Early-review flagging and unknown values.
- Missing gestational age and non-evaluable cases.

Latest recorded result: **6 tests passed**.

## 11. AI Tool Usage Disclosure

ChatGPT was used as an assistance tool for understanding the starter pipeline, debugging, discussing data-cleaning approaches, and improving documentation and test coverage.

The implementation and assumptions were reviewed through local execution, inspection of generated outputs, and automated tests. Clinical data decisions were treated conservatively: ambiguous values were flagged rather than silently changed.

## 12. Future Improvements

With more time or for production deployment, I would consider:

- Adding structured logging and configurable error handling.
- Implementing stronger schema and data-contract validation.
- Processing larger datasets incrementally or in batches.
- Adding automated pipeline monitoring and alerting.
- Storing outputs in cloud object storage.
- Adding versioned data snapshots and reproducible pipeline runs.
- Expanding unit and integration test coverage.

---

**Project:** Origin Medical Data Operations Engineering Role Challenge
