import math

from term_arbitrage import (
    breakeven_price,
    negative_months,
    net_position_table,
    summarize,
    worst_month,
)

FLAT = {"etl_long": 0.5}
TIERED = {"etl_long": [(12, 1.0), (36, 0.5)]}  # months 1-12 at 100%, months 13-36 at 50%


def test_flat_breakeven_is_half_price():
    # worst month 12: savings 12*(P - p) vs ETL 24*0.5*p  ->  p = P / 2
    assert math.isclose(breakeven_price(1000, **FLAT), 500, rel_tol=1e-9)


def test_passing_case_worst_month_is_12():
    rows = net_position_table(1000, 480, **FLAT)
    month, value = worst_month(rows)
    # savings 12*(1000-480) = 6240 vs ETL 24*0.5*480 = 5760
    assert month == 12 and math.isclose(value, 480)


def test_v_shape_bottoms_at_month_12():
    for p_long in (400, 480, 520, 600):
        rows = net_position_table(1000, p_long, **FLAT)
        assert worst_month(rows)[0] == 12


def test_failing_case_window_and_etp_cannot_fix_month_12():
    rows = net_position_table(1000, 520, **FLAT)
    assert worst_month(rows)[1] < 0
    without = negative_months(rows)
    with_etp = negative_months(rows, "net_with_etp")
    assert 12 in without and 12 in with_etp          # ETP is zero at month 12
    assert len(with_etp) < len(without)              # but it shrinks the window
    assert rows[11]["etp"] == 0


def test_tiered_etl_same_breakeven_as_flat():
    # at month 12 the remaining 24 months are all in the 50% tier, so month 12 is unchanged
    assert math.isclose(breakeven_price(1000, **TIERED), 500, rel_tol=1e-9)


def test_tiered_etl_makes_early_months_worse_and_window_wider():
    flat = net_position_table(1000, 520, **FLAT)
    tier = net_position_table(1000, 520, **TIERED)
    assert math.isclose(flat[11]["net"], tier[11]["net"])      # month 12 identical
    assert len(negative_months(tier)) > len(negative_months(flat))
    assert tier[0]["net"] < flat[0]["net"]                     # early months worse
    # the cost-only net is a flat plateau through month 12 under the 100% first-year tier
    assert math.isclose(tier[0]["net"], tier[11]["net"])


def test_tiered_etl_etp_cushion_still_zero_at_month_12():
    rows = net_position_table(1000, 520, **TIERED)
    assert worst_month(rows, "net_with_etp")[0] == 12
    assert 12 in negative_months(rows, "net_with_etp")
    assert len(negative_months(rows, "net_with_etp")) < len(negative_months(rows))


def test_matching_terms_is_the_zero_exposure_case():
    # long term == customer term: nothing to absorb, net never negative at any discount
    rows = net_position_table(1000, 900, customer_term=12, wholesale_term=12, **FLAT)
    assert worst_month(rows)[1] >= 0


def test_summarize_keys():
    s = summarize(1000, 480, **FLAT)
    assert s["passes"] and math.isclose(s["breakeven_discount"], 0.5, rel_tol=1e-9)
