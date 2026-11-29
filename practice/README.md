# An independent walkthrough

A county program lead wants the seven-day follow-up rate as of July 1, 2025. Before opening the reference query, use the two files in this folder to write down the eligible referrals, which have timely contact, and which contact events deserve investigation. Write the SQL in your own scratch file. Explain how a voicemail, a cutoff-day contact, and a possible duplicate affect your answer.

Next predict what changes at 14 days. When ready, compare your tables with the supplied implementation. From the project directory run:

```sh
uv run --frozen --python 3.12 python audit.py --referrals practice/referrals.csv --contacts practice/contacts.csv --cutoff 2025-07-01 --window 7 --out practice-results/7
uv run --frozen --python 3.12 python audit.py --referrals practice/referrals.csv --contacts practice/contacts.csv --cutoff 2025-07-01 --window 14 --out practice-results/14
```

These are fresh invented records. If you later describe the exercise in an interview, use the work and assistance you actually used.
