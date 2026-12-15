# Runbook: petrol price verification alert

Trigger: a verified source reports a change of more than ₹5/litre versus the previous verified price (D17/D18).
No verified price source is approved yet (D16 OPEN), so this runs only in tests today.

While open: the app shows the previous verified price with its effective date and "New price under review"; it
does not use it for cost unless the user explicitly chooses the last-known price (with a warning) or enters a price.

1. `uv run fueltrip-pipelines price-alert list`
2. Check the official source for the region and date.
3. Confirm: `uv run fueltrip-pipelines price-alert resolve <id> --resolution confirm --reviewer "Name"`
   Correct: `... --resolution correct --price 101.20 --reviewer "Name"`
   Both write a **new** price row; previous rows are never modified (database trigger enforced).
