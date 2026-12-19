# Sample data (FAKE)

Hand-written test data in the same shape as the real Apify actor output
(`jungle_synthesizer/equibase-us-horse-racing-scraper`, results mode): one JSON
list of race records per day, trimmed to the fields `common/parsing.py` reads.
**Not real results.** Race names are real (so big-event detection can be
tested); horses are fictional. Real output, trimmed, is in
`tests/fixtures/equibase_2026-11-28.json`.

Scenarios covered:
- `2026-04-04.json`: G2 won by *Copper Lantern*, G3, claiming, allowance.
- `2026-05-02.json`: Kentucky Derby (G1) won by *Copper Lantern* again (win
  streak), a longshot G1 winner (~$62 payout), claiming, maiden.
- `2026-05-03.json`: ordinary day: allowance, claiming, an ungraded stake.
- `Copper Lantern (KY)` vs `Copper Lantern` spelling to test name matching.
