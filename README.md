# Which referrals received follow-up within 30 days?

**Two of four eligible referrals received recorded contact on time (50%).** The five input referrals include one opened June 15. It already received service, but its 30-day observation window is still open at the June 30 cutoff. One eligible referral has no valid recorded contact. Read the [manager’s brief](results/decision.md), [five-row audit](results/referral_audit.csv) and [contact exceptions](results/exceptions.csv).

## Reproduce it

Run `bash verify.sh` with [uv](https://docs.astral.sh/uv/). The lock file pins the Python packages. First use downloads them if absent. To change the question, run `uv run --frozen --python 3.12 python audit.py --window 14 --out results/14-day`. At the same cutoff this yields **2/5**. B becomes late and E becomes eligible, so the numerator stays two even though its members change.

The unit is one referral, even when the same referral has several successful contacts. Eligibility requires a full window as of the cutoff. Any successful contact from referral day through the final day counts. A voicemail is an attempt. A contact before its referral, after the cutoff or linked to an unknown ID appears in the exceptions ledger and cannot qualify. Timing uses calendar dates. For historical as-known-at reporting, a real source would also need the time each event was entered.

The [SQL](referrals.sql) ranks successful contact events per referral, then left-joins the first to the full cohort. The [independent pandas check](audit.py) groups valid events separately. Verification compares every row with the other implementation and checks both against a small [hand-scored reference](data/expected.csv). Counting three timely contact rows among the four eligible referrals would incorrectly report 75%.

Codex authored this demonstration, its fixtures and its conclusions. Inputs are synthetic. The [Recidiviz public data platform](https://github.com/Recidiviz/pulse-data) illustrates the broader source-record-to-metric problem. This exercise uses an independently specified referral rule.

For interview preparation, try the [fresh six-referral case](practice/README.md). It includes the inputs and comparison commands so you can attempt the calculation before viewing the reference output.
