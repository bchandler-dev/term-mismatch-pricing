# Term-mismatch arbitrage

A small, dependency-free Python function for a wholesale telecom sourcing question:

> An end customer commits for 12 months. Should I buy the underlying circuit on a matching
> 12-month term, or on a longer, cheaper 36-month term and absorb the early-termination
> liability (ETL)?

It started as a nine-table Excel proof I built by hand, had peer-reviewed, and which is now
built into a pricing tool. This repo re-implements the logic in code so it can be run for
any price pair, ETL structure or term length. **All numbers here are illustrative.**

## The test

For every month `m` the customer could terminate, compare total cash out:

```
net(m) = cost_matching(m) - cost_long(m)        # >= 0 means the long term is no worse
```

- Matching term: pay `m` months, plus the ETL on the rest of the 12-month term. After month
  12 the service rolls month-to-month at the same price, with no ETL.
- Long term: pay `m` months, plus the ETL on the rest of the 36-month term. ETL can be flat
  (`0.5`) or tiered by month of term (`[(12, 1.0), (36, 0.5)]`: months 1-12 at 100%,
  months 13-36 at 50%, each remaining month charged at its own tier's rate).
- The end customer's early-termination penalty (ETP) is a cushion that shrinks to zero at
  month 12: `retail * (12 - m)`.

## The result

`net(m)` is V-shaped and its minimum is **month 12**, the first month the customer is free
to leave. The ETP is zero exactly there, so it can soften earlier months but can never
rescue month 12. The verdict is decided by one inequality:

```
p_long <= p_match * Tc / (Tc + e * (Tw - Tc))
```

`Tc` = customer term, `Tw` = wholesale term, `e` = ETL fraction on the months after `Tc`.
For 12/36 months and a 50% ETL this is `p_long <= p_match / 2`: the long term has to be at
least 50% cheaper. A 25% ETL needs only about 33%; a 100% ETL on the later months needs 67%.

## Use

```python
from term_arbitrage import net_position_table, summarize

summarize(1000, 480, etl_long=0.5)
# worst month 12: +480, passes; break-even long price 500 (50% discount)

summarize(1000, 520, etl_long=[(12, 1.0), (36, 0.5)])
# fails at month 12 even with the ETP cushion; without it months 1-12 are all negative
```

Run `python term_arbitrage.py` for a printed comparison, and `pytest` for the tests.

## Assumptions and limits

- Prices are per month and apply to the whole term; no discounting of cash flows.
- Retail price defaults to pass-through (`p_long * 1.25`). Pass `retail=` to hold a fixed
  price instead.
- The ETP equals the retail price times the months left in the customer's commitment.
- Month-to-month rollover after the matching term ends is at the same price with no ETL.
- This compares two purchasing choices for the same circuit. It doesn't model churn
  probabilities or the volume won by a lower retail price.
