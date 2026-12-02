# CSV ingestion and analysis quick test

Run from the repository's `backend/` directory:

```bash
python -m unittest discover -s tests -v
```

Try the pipeline with your own CSV:

```bash
python - <<'PY'
from pathlib import Path
from leadchecker.pipeline import import_csv
result = import_csv(Path("sample_leads.csv").read_text(encoding="utf-8"), "gym")
print("Imported:", result["imported"])
print("Duplicates skipped:", result["duplicates_skipped"])
print("Invalid rows:", result["invalid_rows"])
print("Analysis:", result["analysis"])
for lead in result["leads"]:
    print(lead["full_name"], lead["score"], lead["score_band"], lead["score_reasons"])
PY
```

CSV headers must include `full_name`. Useful optional columns include
`phone,email,source,need,requirement,service,consent_status,stage,preferred_time,
preferred_date,preferred_slot,preferred_branch,budget_range,preferred_area,course,product,quantity`.
Industry-specific fields are retained as supplied. Maximum upload size is 1 MB
and maximum data rows is 1,000. Duplicate phone numbers or email addresses are
skipped after normalization.

Consent values are restricted to `granted`, `denied`, or `unknown`. Any
unrecognized value becomes `unknown`; importing a record never creates consent.
Scores are explainable prioritization signals, not predicted conversion probabilities.
This is a local processing module, not yet a hosted API or persistent database import.
