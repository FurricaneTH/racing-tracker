# Sample data (FAKE)

Hand-written test data in a guessed Equibase-like shape. **Not real results.**
Race names are real (so big-event detection can be tested); horses, jockeys and
trainers are fictional. When the real Apify output is available, update the
shape here and in `common/parsing.py` to match it.

Scenarios covered:
- `2026-04-04.json`: G2 won by *Copper Lantern*, G3, claiming, allowance.
- `2026-05-02.json`: Kentucky Derby (G1) won by *Copper Lantern* again (win
  streak), a longshot G1 winner (~$62 payout), claiming, maiden.
- `2026-05-03.json`: ordinary day: allowance, claiming, an ungraded stake.
- `Copper Lantern (KY)` vs `Copper Lantern` spelling to test name matching.
