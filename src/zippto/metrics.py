"""Business metrics. The dashboard, the reports and Ask the Data all call these functions."""
import pandas as pd


def contribution_total(df, grid=None):
    """Total contribution. With a store-night grid, the cost of empty store-nights is included."""
    total = df["contribution"].sum()
    if grid is not None and len(grid):
        total -= grid.loc[grid["orders"] == 0, "night_store_cost"].sum()
    return total


def summary(df, grid=None):
    """Headline KPIs for any slice of delivered orders."""
    n = len(df)
    if n == 0:
        return {"orders": 0}
    gmv = df["gmv"].sum()
    return {
        "orders": n,
        "gmv": gmv,
        "refunds": df["refund_amount"].sum(),
        "net_gmv": gmv - df["refund_amount"].sum(),
        "aov": gmv / n,
        "on_time_pct": 100 * df["on_time"].mean(),
        "refund_rate_pct": 100 * df["refund_amount"].sum() / gmv,
        "contribution": contribution_total(df, grid),
        "cm_per_order": contribution_total(df, grid) / n,
    }


def night_repeat_rate(df):
    """Of customers with at least one night order, the % with two or more."""
    counts = df[df["is_night"] & df["since_launch"]].groupby("customer_id").size()
    if counts.empty:
        return float("nan"), 0, 0
    repeaters = int((counts >= 2).sum())
    return 100 * repeaters / len(counts), repeaters, len(counts)


def unit_economics(df, by):
    """Per-order build-up from GMV down to contribution, grouped by one or more columns."""
    g = df.groupby(by, observed=True)
    out = g.agg(orders=("order_id", "size"), gmv=("gmv", "sum"), discount=("discount", "sum"),
                delivery_fee=("delivery_fee", "sum"), net_revenue=("net_revenue", "sum"),
                rider_cost=("rider_cost", "sum"), packaging_cost=("packaging_cost", "sum"),
                night_store_cost=("night_store_cost", "sum"), contribution=("contribution", "sum"),
                refunds=("refund_amount", "sum"))
    per_order = out.div(out["orders"], axis=0).drop(columns="orders").add_suffix("_per_order")
    out = pd.concat([out, per_order], axis=1)
    out["cm_after_refunds_per_order"] = (out["contribution"] - out["refunds"]) / out["orders"]
    return out.reset_index()


def business_answers(delivered, experiment, log):
    """The 12 questions. Returns a dict of plain Python values."""
    post = delivered[delivered["since_launch"]]
    night, day = post[post["is_night"]], post[~post["is_night"]]
    city = post.groupby("city")[["gmv", "refund_amount"]].sum()
    city["net_gmv"] = city["gmv"] - city["refund_amount"]
    city = city.sort_values("net_gmv", ascending=False)
    night_city = night.groupby("city")["contribution"].mean().sort_values()
    rate, repeaters, night_customers = night_repeat_rate(post)

    assigned = experiment.groupby("experiment_group").size()
    orders_per_group = night.groupby("experiment_group").size()
    per_user = orders_per_group / assigned
    steps = log.set_index("step")["rows_affected"]

    return {
        "q1_delivered_orders": len(delivered),
        "q2_net_gmv_by_city": {c: round(float(v), 2) for c, v in city["net_gmv"].items()},
        "q3_night_share_pct": 100 * len(night) / len(post),
        "q3_night_orders": len(night),
        "q3_orders_since_launch": len(post),
        "q4_aov_night": night["gmv"].mean(),
        "q4_aov_day": day["gmv"].mean(),
        "q5_on_time_night_pct": 100 * night["on_time"].mean(),
        "q5_on_time_day_pct": 100 * day["on_time"].mean(),
        "q6_cm_night": night["contribution"].mean(),
        "q6_cm_day": day["contribution"].mean(),
        "q7_city": night_city.index[0],
        "q7_night_cm_by_city": {c: float(v) for c, v in night_city.items()},
        "q8_repeat_rate_pct": rate,
        "q8_repeaters": repeaters,
        "q8_night_customers": night_customers,
        "q9_refund_rate_night_pct": 100 * night["refund_amount"].sum() / night["gmv"].sum(),
        "q9_refund_rate_day_pct": 100 * day["refund_amount"].sum() / day["gmv"].sum(),
        "q10_duplicates_removed": int(steps[3]),
        "q11_utc_rows": int(steps[2]),
        "q12_assigned": {k: int(v) for k, v in assigned.items()},
        "q12_night_orders": {k: int(v) for k, v in orders_per_group.items()},
        "q12_per_user": {k: float(v) for k, v in per_user.items()},
        "q12_lift_pct": 100 * (per_user["free_delivery"] / per_user["control"] - 1),
    }
