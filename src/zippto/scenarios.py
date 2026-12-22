"""Break-even points and what-if cases for the night operation.

The what-ifs reuse observed averages only. Their assumption: without free delivery
every customer behaves like the control group did in weeks 9-16.
"""
import pandas as pd


def night_orders_frame(delivered):
    night = delivered[delivered["is_night"] & delivered["since_launch"]].copy()
    night["cm_before_store"] = night["contribution"] + night["night_store_cost"]
    night["cm_before_store_after_refunds"] = night["cm_before_store"] - night["refund_amount"]
    return night


def breakeven(delivered, store_nights):
    """Orders needed per store-night to cover the Rs 2,300 store cost."""
    night = night_orders_frame(delivered)
    cost = float(store_nights["night_store_cost"].iloc[0])
    rows = []
    for label, part in [("Actual mix (both experiment groups)", night),
                        ("Rs 25 fee (control group)", night[night["experiment_group"] == "control"]),
                        ("Free delivery group", night[night["experiment_group"] == "free_delivery"])]:
        margin = part["cm_before_store"].mean()
        rows.append({"pricing": label, "cm_before_store_per_order": margin,
                     "breakeven_orders_per_store_night": cost / margin})
    out = pd.DataFrame(rows)
    out["actual_orders_per_store_night"] = len(night) / len(store_nights)
    return out


def city_scenarios(delivered, store_nights, experiment, customers):
    """Eight-week night contribution by city: actual, and with free delivery switched off."""
    night = night_orders_frame(delivered)
    control = night[night["experiment_group"] == "control"]
    assigned = experiment.merge(customers, on="customer_id")
    all_customers = assigned.groupby("city").size()
    control_customers = assigned[assigned["experiment_group"] == "control"].groupby("city").size()

    out = pd.DataFrame({
        "night_stores": store_nights.groupby("city")["store_id"].nunique(),
        "store_cost": store_nights.groupby("city")["night_store_cost"].sum(),
        "actual_orders": night.groupby("city").size(),
        "actual_contribution": night.groupby("city")["contribution"].sum(),
        "no_free_delivery_orders": control.groupby("city").size() / control_customers * all_customers,
        "control_cm_before_store": control.groupby("city")["cm_before_store"].mean(),
        "control_cm_after_refunds": control.groupby("city")["cm_before_store_after_refunds"].mean(),
        "actual_refunds": night.groupby("city")["refund_amount"].sum(),
    })
    out["no_free_delivery_contribution"] = (
        out["no_free_delivery_orders"] * out["control_cm_before_store"] - out["store_cost"])
    out["no_free_delivery_contribution_after_refunds"] = (
        out["no_free_delivery_orders"] * out["control_cm_after_refunds"] - out["store_cost"])
    nights = store_nights["order_date"].nunique()
    out["actual_orders_per_store_night"] = out["actual_orders"] / (out["night_stores"] * nights)
    out["breakeven_at_rs25"] = float(store_nights["night_store_cost"].iloc[0]) / out["control_cm_before_store"]
    store_cost = float(store_nights["night_store_cost"].iloc[0])
    out["breakeven_after_refunds"] = store_cost / out["control_cm_after_refunds"]
    out["expected_orders_per_store_night_at_rs25"] = out["no_free_delivery_orders"] / (out["night_stores"] * nights)
    return out.rename_axis("city").reset_index()
