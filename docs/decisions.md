# Data decisions

| Decision | Reason | Alternative |
|---|---|---|
| Retain Sunday as Sunday and mark it for review | The workbook consistently contains Sunday rows, but the original PDF evidence is unavailable | Silently remap Sunday to Monday |
| Correct 329 to 1329 only with visible nearby 1329 evidence | The OCR error appears plausible and the adjacent-slot context supports it | Leave 329 unchanged |
| Keep B8 and missing rooms instead of deleting | Impossible and missing values can be useful review flags | Guess a real batch or room |
| Assign 22 assumed students to every lab event, even when its batch is missing | Lab rows use the configured batch-strength assumption; missing labels remain flagged and are not inferred | Treat a missing-batch lab as a 66-student lecture |
| Use 66 per division and 22 per lab batch | Configured assumptions because real strength is absent | Invent per-subject headcounts |
