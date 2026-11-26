"""Term-mismatch arbitrage: is a long wholesale term safe behind a shorter retail commitment?

Question: an end customer commits for `customer_term` months (default 12). Should the
wholesale circuit be bought on a matching term, or on a longer, cheaper term
(`wholesale_term`, default 36) and the early-termination liability (ETL) absorbed?

The test, month by month: if the customer terminates after paying `m` months, is total
cash out on the long term at or below total cash out on the matching term?

    net(m) = cost_matching(m) - cost_long(m)        (>= 0 means the long term is no worse)

Key result: net(m) is V-shaped and bottoms out at m = customer_term, the first month the
customer is free to leave. The retail ETP is zero in that month, so it cannot change the
verdict. It only cushions earlier months.

All prices are per month. Illustrative numbers only.
"""
from __future__ import annotations

from typing import List, Sequence, Tuple, Union

# An ETL setting is either a flat fraction (0.5) or tiers by month of the term,
# [(through_month, fraction), ...]. [(12, 1.0), (36, 0.5)] means months 1-12 of the term
# carry a 100% ETL and months 13-36 carry 50%. Each *remaining* month is charged at the
# rate of the tier it falls in (bracket style, not a cliff).
Etl = Union[float, Sequence[Tuple[int, float]]]


def _pct_for_term_month(etl: Etl, k: int) -> float:
    if isinstance(etl, (int, float)):
        return float(etl)
    for through_month, pct in etl:
        if k <= through_month:
            return pct
    return etl[-1][1]


def _etl_amount(etl: Etl, price: float, m: int, term: int) -> float:
    """ETL owed if service ends after `m` paid months of a `term`-month contract."""
    return price * sum(_pct_for_term_month(etl, k) for k in range(m + 1, term + 1))


def net_position_table(
    p_match: float,
    p_long: float,
    *,
    etl_match: Etl = 1.0,
    etl_long: Etl = 0.5,
    customer_term: int = 12,
    wholesale_term: int = 36,
    retail: float | None = None,
    markup: float = 0.25,
    etp_pct: float = 1.0,
) -> List[dict]:
    """One row per possible termination month (1..wholesale_term).

    p_match: monthly price of the wholesale term that matches the customer's commitment.
    p_long:  monthly price of the longer wholesale term.
    After `customer_term` the matching service is assumed to roll month-to-month at the
    same price with no ETL.
    retail:  monthly price to the end customer. Default is pass-through: p_long * (1 + markup).
    """
    retail = p_long * (1 + markup) if retail is None else retail
    rows = []
    for m in range(1, wholesale_term + 1):
        cost_match = p_match * m + _etl_amount(etl_match, p_match, m, customer_term)
        cost_long = p_long * m + _etl_amount(etl_long, p_long, m, wholesale_term)
        net = cost_match - cost_long
        etp = etp_pct * retail * max(customer_term - m, 0)
        rows.append(
            {
                "month": m,
                "cost_matching": cost_match,
                "cost_long": cost_long,
                "net": net,  # binding test
                "etp": etp,  # end-customer penalty received by us (zero from customer_term on)
                "net_with_etp": net + etp,  # cushion view (as in the Excel proof)
            }
        )
    return rows


def worst_month(rows: List[dict], key: str = "net") -> Tuple[int, float]:
    """(month, value) of the lowest net position (ties go to the latest month)."""
    row = min(rows, key=lambda r: (r[key], -r["month"]))
    return row["month"], row[key]


def negative_months(rows: List[dict], key: str = "net") -> List[int]:
    return [r["month"] for r in rows if r[key] < 0]


def breakeven_price(p_match: float, **kwargs) -> float:
    """Highest p_long for which net >= 0 in every termination month (bisection).

    Closed form (binding month = customer_term, Tc; wholesale term Tw):
        p_long <= p_match * Tc / (Tc + e * (Tw - Tc))
    where e is the long-term ETL fraction on the months after Tc (0.5 -> half price).
    """
    lo, hi = 0.0, float(p_match)
    for _ in range(80):
        mid = (lo + hi) / 2
        if worst_month(net_position_table(p_match, mid, **kwargs))[1] >= 0:
            lo = mid
        else:
            hi = mid
    return lo


def summarize(p_match: float, p_long: float, **kwargs) -> dict:
    rows = net_position_table(p_match, p_long, **kwargs)
    be = breakeven_price(p_match, **kwargs)
    return {
        "worst_month": worst_month(rows),
        "worst_month_with_etp": worst_month(rows, "net_with_etp"),
        "negative_months": negative_months(rows),
        "negative_months_with_etp": negative_months(rows, "net_with_etp"),
        "breakeven_price": be,
        "breakeven_discount": 1 - be / p_match,
        "passes": worst_month(rows)[1] >= 0,
    }


if __name__ == "__main__":
    for label, kw in [
        ("flat 50% ETL on the long term", {"etl_long": 0.5}),
        ("100% ETL in months 1-12, then 50%", {"etl_long": [(12, 1.0), (36, 0.5)]}),
    ]:
        for p_long in (480, 520):
            s = summarize(1000, p_long, **kw)
            print(f"{label} | matching $1000, long ${p_long}")
            print(f"  worst month {s['worst_month'][0]}: {s['worst_month'][1]:+,.0f}  passes={s['passes']}")
            print(f"  negative months without ETP: {s['negative_months']}")
            print(f"  negative months with ETP:    {s['negative_months_with_etp']}")
            print(f"  break-even long price ${s['breakeven_price']:,.2f} "
                  f"({s['breakeven_discount']:.1%} discount)\n")
