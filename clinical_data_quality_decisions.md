# Clinical Data Quality Decisions

## AC/HC measurement review

The supplied `fetal_biometry.csv` contains 438 records with numeric AC and HC values. Across these rows, the AC/HC ratio ranges from approximately 0.230 to 0.371, with a median of approximately 0.295. All 438 records fall below the broad engineering screening threshold of 0.5. This consistent pattern suggests a possible systematic scale, unit, or source-field-definition issue rather than isolated outliers.

This is a data-engineering observation, not a clinical conclusion. The 0.5-1.5 screening band is a deliberately broad review heuristic, not a validated obstetric reference interval. The pipeline preserves the supplied AC and HC values, calculates a derived ratio, and writes affected rows to `outputs/ac_hc_measurement_review.csv` and `outputs/data_quality_issues.csv`. It does not multiply, convert, replace, or discard measurements.

**Required follow-up:** confirm the AC field definition and units with the source-system owner or clinical data dictionary. Only after confirmation should a documented, tested transformation be introduced.

## Other conservative handling decisions

- Birth-weight values that may be in a different unit are flagged; no automatic conversion is performed without a source definition.
- Maternal ages outside the broad configured review range are flagged; source values are retained.
- Binary or numeric risk values are not mapped to High/Low/Normal without a data dictionary.
- Missing clinical values are not imputed.
- The core completeness metric measures whether five configured fields were populated; it does not certify clinical validity.
- Quality issue counts count issue records, not unique patients or studies.
