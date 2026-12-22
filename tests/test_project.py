"""Run with:  pytest -q   (needs the raw files in data/raw)."""
import sys
from pathlib import Path

import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "scripts")]

import run_sql  # noqa: E402
from zippto import analysis, ask, cleaning, config as C  # noqa: E402


@pytest.fixture(scope="module")
def r():
    return analysis.run_all()


@pytest.fixture(scope="module")
def sql():
    return run_sql.run()


def test_row_counts_reconcile(r):
    log = r["log"].set_index("step")
    removed = log.loc[3, "rows_affected"] + log.loc[4, "rows_affected"] + log.loc[6, "rows_affected"]
    assert len(r["raw"]["orders"]) - removed == len(r["orders"])
    assert len(r["delivered"]) == (r["orders"]["status"] == "DELIVERED").sum()


def test_clean_data_is_clean(r):
    d = r["delivered"]
    assert d["order_id"].is_unique
    assert set(d["city"]) == {"Bengaluru", "Mumbai", "Gurugram", "Hyderabad"}
    assert (d["gmv"] > 0).all() and (d["customer_id"] != "C_TEST_QA").all()
    assert d["created_at_ist"].min() >= C.DATA_START
    assert d["created_at_ist"].max() < C.DATA_END + pd.Timedelta(days=1)


def test_timezone_conversion():
    frame = pd.DataFrame({"created_at": ["2026-09-30T19:45:00Z", "2026-10-01 01:15:00"]})
    stamps, is_utc = cleaning.to_ist(frame)
    assert list(stamps) == [pd.Timestamp("2026-10-01 01:15:00")] * 2
    assert list(is_utc) == [True, False]


def test_night_boundaries(r):
    raw = r["raw"]
    sample = r["orders"].query("status == 'DELIVERED'").head(4).copy()
    sample["created_at_ist"] = pd.to_datetime(
        ["2026-09-30 23:59:59", "2026-10-01 00:00:00", "2026-10-01 03:59:59", "2026-10-01 04:00:00"])
    flags = cleaning.add_features(sample, r["refunds"], raw)["is_night"]
    assert list(flags) == [False, True, True, False]


def test_contribution_by_hand(r):
    """Recompute one night order from the cost files without using the pipeline columns."""
    d = r["delivered"]
    row = d[d["is_night"] & d["since_launch"]].iloc[0]
    same_store_night = d[(d["store_id"] == row["store_id"]) & (d["order_date"] == row["order_date"]) & d["is_night"]]
    expected = 0.22 * (row["gmv"] - row["discount"]) + row["delivery_fee"] - 58 - 7 - 2300 / len(same_store_night)
    assert row["contribution"] == pytest.approx(expected)


def test_store_cost_is_fully_charged(r):
    d, grid = r["delivered"], r["store_nights"]
    empty = grid.loc[grid["orders"] == 0, "night_store_cost"].sum()
    assert len(grid) == 16 * 56
    assert d["night_store_cost"].sum() + empty == pytest.approx(grid["night_store_cost"].sum())


def test_empty_store_night_still_costs_money(r):
    raw, d = r["raw"], r["delivered"]
    first = d[d["is_night"] & d["since_launch"]].iloc[0]
    without = d[~((d["store_id"] == first["store_id"]) & (d["order_date"] == first["order_date"]) & d["is_night"])]
    grid = cleaning.store_night_grid(without, raw)
    assert (grid["orders"] == 0).sum() == 1 and len(grid) == len(r["store_nights"])


def test_sql_matches_pandas(r, sql):
    a = r["answers"]
    by_period = lambda q, col: sql[q].set_index("period")[col]
    assert sql["Q1"].iloc[0, 0] == a["q1_delivered_orders"]
    assert list(sql["Q2"]["city"]) == list(a["q2_net_gmv_by_city"])
    assert list(sql["Q2"]["net_gmv"]) == pytest.approx(list(a["q2_net_gmv_by_city"].values()), abs=0.01)
    assert sql["Q3"]["night_share_pct"][0] == pytest.approx(a["q3_night_share_pct"], abs=0.005)
    for question, column, key in [("Q4", "aov", "q4_aov_{}"), ("Q5", "on_time_pct", "q5_on_time_{}_pct"),
                                  ("Q6", "cm_per_order", "q6_cm_{}"), ("Q9", "refund_rate_pct", "q9_refund_rate_{}_pct")]:
        values = by_period(question, column)
        assert values["Night"] == pytest.approx(a[key.format("night")], abs=0.005)
        assert values["Day"] == pytest.approx(a[key.format("day")], abs=0.005)
    assert sql["Q7"]["city"][0] == a["q7_city"]
    assert sql["Q8"]["repeat_rate_pct"][0] == pytest.approx(a["q8_repeat_rate_pct"], abs=0.005)
    assert sql["Q10"].iloc[0, 0] == a["q10_duplicates_removed"]
    assert sql["Q11"].iloc[0, 0] == a["q11_utc_rows"]
    rows = sql["Q12"].set_index("experiment_group")
    for group, value in a["q12_per_user"].items():
        assert rows.loc[group, "night_orders_per_user"] == pytest.approx(value, abs=0.00005)
    assert rows.loc["free_delivery", "lift_vs_control_pct"] == pytest.approx(a["q12_lift_pct"], abs=0.005)


def test_sql_economics_and_weekly_lift_match(r, sql):
    band = r["by_band"]
    assert list(sql["U2"]["cm_per_order"]) == pytest.approx(list(band["contribution_per_order"]), abs=0.005)
    assert list(sql["E3"]["lift_pct"]) == pytest.approx(list(r["weekly_effect"]["lift_pct"]), abs=0.006)


@pytest.mark.parametrize("question, expected", [
    ("how many delivered orders are there", "316,981"),
    ("average order value at night since launch", "Rs 475.08"),
    # regression: this once returned the total (-17,816) instead of the per-order figure
    ("contribution margin per night order in BLR", "Rs -1.77"),
    ("contribution margin per order by city for night orders", "Hyderabad: Rs -52.14"),
    ("night repeat rate", "85.72%"),
])
def test_ask_answers(r, question, expected):
    reply = ask.answer(question, r["delivered"])
    assert reply["ok"] and expected in reply["text"]


@pytest.mark.parametrize("question", ["orders in Pune", "why is margin negative", "GMV per day",
                                      "orders per customer", "orders last November"])
def test_ask_refuses_what_it_does_not_understand(r, question):
    assert not ask.answer(question, r["delivered"])["ok"]


def test_dashboard_filters(r):
    from streamlit.testing.v1 import AppTest
    app = AppTest.from_file(str(ROOT / "dashboard" / "app.py"), default_timeout=300).run()
    assert not app.exception
    assert app.metric[0].value == f"{r['delivered']['since_launch'].sum():,}"
    app.sidebar.multiselect[0].set_value(["Bengaluru"]).run()
    app.sidebar.multiselect[1].set_value(["00-04"]).run()
    assert not app.exception and app.metric[0].value == "10,070" and app.metric[3].value == "-₹1.77"
    app.sidebar.multiselect[2].set_value(["control"]).run()
    assert not app.exception and app.metric[0].value == "4,731"
    app.sidebar.multiselect[0].set_value([]).run()
    assert not app.exception and app.warning
