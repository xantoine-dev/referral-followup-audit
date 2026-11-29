"""Reconcile a date-frozen referral numerator and denominator in two implementations."""
import argparse
import csv
from datetime import date
from pathlib import Path

import duckdb
import pandas as pd


ROOT = Path(__file__).resolve().parent
FIELDS = ["referral_id", "referred_on", "first_reached_on", "days_to_contact", "eligible", "outcome"]


def read_input(path, fields, key, date_field):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.reader(stream, strict=True)
        if next(reader, None) != fields:
            raise ValueError(f"{path.name} must have fields {fields}")
        rows = []
        for row in reader:
            if len(row) != len(fields):
                raise ValueError(f"{path.name}: wrong field count at line {reader.line_num}")
            rows.append(row)
    table = pd.DataFrame(rows, columns=fields, dtype="string")
    if any(table[field].str.strip().eq("").any() for field in fields):
        raise ValueError(f"empty field in {path.name}")
    # Replayed identical events are idempotent. A key reused with different values is ambiguous.
    table = table.drop_duplicates()
    if table[key].duplicated().any():
        raise ValueError(f"conflicting {key}")
    if not all(date.fromisoformat(value).isoformat() == value for value in table[date_field]):
        raise ValueError(f"expected YYYY-MM-DD in {date_field}")
    return table.astype("string")


def pandas_audit(referrals, contacts, cutoff, window):
    dates = referrals.set_index("referral_id")["referred_on"].map(date.fromisoformat)
    exceptions, reached = [], []
    for event in contacts.itertuples(index=False):
        day = date.fromisoformat(event.contact_on)
        if event.referral_id not in dates:
            reason = "unknown referral"
        elif day < dates[event.referral_id]:
            reason = "before referral"
        elif day > cutoff:
            reason = "after cutoff"
        else:
            if event.disposition == "reached":
                reached.append((event.referral_id, day))
            continue
        exceptions.append((event.contact_id, event.referral_id, event.contact_on, reason))
    first = pd.DataFrame(reached, columns=["id", "day"]).groupby("id")["day"].min()
    rows = []
    for key, referred in dates.sort_index().items():
        contact = first.get(key)
        elapsed = (contact - referred).days if contact is not None else None
        age = (cutoff - referred).days
        if age < 0:
            outcome = "after cutoff"
        elif age < window:
            outcome = "window open"
        elif elapsed is None:
            outcome = "no contact"
        else:
            outcome = "on time" if elapsed <= window else "late"
        rows.append((key, referred.isoformat(), contact.isoformat() if contact else None,
                     elapsed, age >= window, outcome))
    return (pd.DataFrame(rows, columns=FIELDS),
            pd.DataFrame(exceptions, columns=["contact_id", "referral_id", "contact_on", "reason"]))


def canonical(table):
    table = table.copy()
    table["days_to_contact"] = table["days_to_contact"].astype("Int64")
    table["first_reached_on"] = table["first_reached_on"].astype("string")
    return table


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cutoff", type=date.fromisoformat, default=date(2025, 6, 30))
    parser.add_argument("--window", type=int, default=30)
    parser.add_argument("--referrals", type=Path, default=ROOT / "data/referrals.csv")
    parser.add_argument("--contacts", type=Path, default=ROOT / "data/contacts.csv")
    parser.add_argument("--out", type=Path, default=ROOT / "results")
    args = parser.parse_args()
    if args.window < 0:
        parser.error("window must be zero or greater")
    try:
        referrals = read_input(args.referrals, ["referral_id", "referred_on"], "referral_id", "referred_on")
        contacts = read_input(args.contacts, ["contact_id", "referral_id", "contact_on", "disposition"],
                              "contact_id", "contact_on")
        if not set(contacts["disposition"]).issubset({"reached", "left_message"}):
            raise ValueError("unrecognized contact disposition")
    except (ValueError, csv.Error, OSError) as exc:
        parser.error(str(exc))
    with duckdb.connect() as database:
        database.register("referrals", referrals)
        database.register("contacts", contacts)
        sql_result = database.execute((ROOT / "referrals.sql").read_text(),
                                      {"cutoff": args.cutoff, "window_days": args.window}).fetchdf()
    independent, exceptions = pandas_audit(referrals, contacts, args.cutoff, args.window)
    sql_result, independent = canonical(sql_result), canonical(independent)
    pd.testing.assert_frame_equal(sql_result, independent, check_dtype=False)
    args.out.mkdir(parents=True, exist_ok=True)
    for name, frame in [("referral_audit", sql_result), ("pandas_check", independent), ("exceptions", exceptions)]:
        frame.to_csv(args.out / f"{name}.csv", index=False)
    numerator = (sql_result["outcome"] == "on time").sum()
    denominator = sql_result["eligible"].sum()
    finding = (f"{numerator} of {denominator} eligible referrals received contact on time "
               f"({numerator / denominator:.1%})." if denominator else "No eligible referrals at this cutoff.")
    counts = sql_result["outcome"].value_counts()
    memo = (f"# Referral follow-up through {args.cutoff}\n\n{finding}\n\n"
            f"The observation window is {args.window} calendar days. "
            f"{counts.get('window open', 0)} referral(s) still have an open window. "
            f"{counts.get('no contact', 0)} eligible referral(s) have no recorded successful contact.\n\n"
            f"Investigate the {len(exceptions)} contact exceptions in [the row ledger](exceptions.csv). "
            "Check source records before interpreting a missing contact as an actual service gap. "
            "The [referral table](referral_audit.csv) identifies the cases.\n")
    (args.out / "decision.md").write_text(memo)
    print(finding)


if __name__ == "__main__":
    main()
