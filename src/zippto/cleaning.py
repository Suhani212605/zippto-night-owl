"""Turn the raw order file into one clean row per order.

The raw files are only read, never modified. Every step records how many rows
went in, how many came out and how many were touched, so the quality report is
produced by the same code that does the cleaning.
"""
import json

import numpy as np
import pandas as pd

from . import config as C


def load_raw(raw_dir=C.RAW_DIR):
    missing = [f for f in C.REQUIRED_FILES if not (raw_dir / f).exists()]
    if missing:
        raise FileNotFoundError(f"Missing in {raw_dir}: {', '.join(missing)}. See data/README.md.")
    return {
        "orders": pd.read_csv(raw_dir / "orders.csv"),
        "customers": pd.read_csv(raw_dir / "customers.csv"),
        "stores": pd.read_csv(raw_dir / "stores.csv"),
        "riders": pd.read_csv(raw_dir / "riders.csv"),
        "experiment": pd.read_csv(raw_dir / "experiment_assignment.csv"),
        "rider_cost": pd.read_csv(raw_dir / "cost_rider_by_hour.csv"),
        "costs": json.loads((raw_dir / "cost_sheet.json").read_text()),
    }


def to_ist(orders):
    """Parse created_at. Values ending in 'Z' are UTC; all others are already IST."""
    is_utc = orders["created_at"].str.endswith("Z")
    text = orders["created_at"].str.rstrip("Z").str.replace("T", " ", regex=False)
    stamp = pd.to_datetime(text, format="%Y-%m-%d %H:%M:%S")
    offset = pd.to_timedelta(np.where(is_utc, C.IST_OFFSET_MINUTES, 0), unit="m")
    return stamp + offset, is_utc


def clean_orders(raw):
    """Return (orders, refunds, log). `orders` holds DELIVERED and CANCELLED rows."""
    df = raw["orders"].copy()
    log = []

    def record(step, issue, found, method, before, after, affected):
        log.append({"step": step, "issue": issue, "how_identified": found, "method": method,
                    "rows_before": before, "rows_affected": affected, "rows_after": after})

    n = len(df)
    exact_duplicates = int(df.duplicated().sum())

    canonical = df["city"].str.strip().str.lower().map(C.CITY_NAMES)
    if canonical.isna().any():
        raise ValueError(f"Unknown city spelling: {df.loc[canonical.isna(), 'city'].unique()}")
    changed = int((canonical != df["city"]).sum())
    record(1, "Inconsistent city spellings",
           f"{df['city'].nunique()} distinct values for 4 cities (aliases, lower case, trailing spaces)",
           "Trim, lower-case and map each alias to one official name", n, n, changed)
    df["city"] = canonical

    df["created_at_ist"], is_utc = to_ist(df)
    record(2, "Mixed UTC and IST timestamps",
           "legacy_pos rows end in 'Z' (UTC); app rows have no suffix (IST)",
           "Add 5 h 30 min to UTC rows; keep IST rows as they are", n, n, int(is_utc.sum()))

    # After steps 1 and 2 the two copies of an order should be identical apart from the source.
    compare = [c for c in df.columns if c not in ("created_at", "source_system")]
    conflicting = df[compare].drop_duplicates()["order_id"].duplicated().sum()
    if conflicting:
        raise ValueError(f"{conflicting} order_ids have conflicting copies; review before dropping")
    df = df.drop_duplicates(subset="order_id", keep="first")
    record(3, "Duplicate order rows",
           f"Same order_id appears twice ({exact_duplicates:,} are byte-identical; the rest differ only "
           "in city spelling or timestamp format)",
           "Confirm both copies agree after steps 1-2, then keep one row per order_id",
           n, len(df), n - len(df))

    before = len(df)
    is_test = df["is_test"] | (df["customer_id"] == "C_TEST_QA")
    df = df[~is_test].copy()
    record(4, "Test orders", "is_test = True (all belong to customer C_TEST_QA with GMV of Rs 1)",
           "Remove", before, len(df), before - len(df))

    delivered = df["status"] == "DELIVERED"
    invalid = int((
        (delivered & df["delivered_minutes"].isna())
        | ((df["status"] != "REFUNDED") & (df["gmv"] <= 0))
        | (df["discount"] < 0) | (df["discount"] > df["gmv"].abs())
        | ~df["store_id"].isin(raw["stores"]["store_id"])
        | ~df["rider_id"].isin(raw["riders"]["rider_id"])
        | ~df["customer_id"].isin(raw["customers"]["customer_id"])
    ).sum())
    if invalid:
        raise ValueError(f"{invalid} rows fail validity checks")
    blank_minutes = int(df["delivered_minutes"].isna().sum())
    record(5, "Missing or invalid values",
           f"{blank_minutes:,} blank delivered_minutes (all cancelled or refund rows); blank promo_code means "
           "no promo; 0 invalid amounts or unknown store/rider/customer keys",
           "No change needed: the blanks are expected for those row types", len(df), len(df), 0)

    before = len(df)
    refunds = df[df["status"] == "REFUNDED"].copy()
    refunds["parent_order_id"] = refunds["order_id"].str.replace("-R$", "", regex=True)
    orders = df[df["status"] != "REFUNDED"].copy()
    parents = orders.set_index("order_id")["status"]
    if not (refunds["parent_order_id"].map(parents) == "DELIVERED").all():
        raise ValueError("A refund row does not link to a delivered order")
    if refunds["parent_order_id"].duplicated().any():
        raise ValueError("An order has more than one refund row")
    record(6, "Refunds stored as negative rows",
           "status = REFUNDED, negative GMV, order_id = original id + '-R', stamped 6 h after the order",
           "Move to a refunds table and attach the amount to the original order, so it is dated by "
           "the order and not by the refund", before, len(orders), len(refunds))

    return orders, refunds, pd.DataFrame(log)


def add_features(orders, refunds, raw):
    """Delivered orders with refund amount, time features, experiment group and costs."""
    df = orders[orders["status"] == "DELIVERED"].copy()
    df["refund_amount"] = df["order_id"].map(
        -refunds.set_index("parent_order_id")["gmv"]).fillna(0.0)

    ist = df["created_at_ist"]
    df["order_date"] = ist.dt.normalize()
    df["hour"] = ist.dt.hour
    df["week"] = (df["order_date"] - C.DATA_START).dt.days // 7 + 1
    df["since_launch"] = ist >= C.LAUNCH
    df["is_night"] = df["hour"].between(C.NIGHT_START_HOUR, C.NIGHT_END_HOUR - 1)
    df["period"] = np.where(df["is_night"], "Night", "Day")
    df["hour_band"] = pd.Categorical.from_codes(df["hour"] // 4, categories=C.HOUR_BANDS, ordered=True)
    df["on_time"] = df["delivered_minutes"] <= df["promised_minutes"]

    groups = raw["experiment"].set_index("customer_id")["experiment_group"]
    df["experiment_group"] = df["customer_id"].map(groups)
    df = df.merge(raw["stores"][["store_id", "night_enabled"]], on="store_id", how="left")

    costs = raw["costs"]
    rider = raw["rider_cost"].set_index("hour")["rider_cost_per_order"]
    df["net_revenue"] = costs["gross_margin_on_goods"] * (df["gmv"] - df["discount"]) + df["delivery_fee"]
    df["rider_cost"] = df["hour"].map(rider)
    df["packaging_cost"] = costs["packaging_cost_per_order"]

    night = df["is_night"] & df["since_launch"]
    per_store_night = df[night].groupby(["store_id", "order_date"])["order_id"].transform("size")
    df["night_store_cost"] = 0.0
    df.loc[night, "night_store_cost"] = costs["night_store_cost_per_store_per_night_inr"] / per_store_night

    df["contribution"] = (df["net_revenue"] - df["rider_cost"]
                          - df["packaging_cost"] - df["night_store_cost"])
    return df.drop(columns=["status", "is_test", "created_at", "source_system"])


def store_night_grid(delivered, raw):
    """Every night-enabled store on every night since launch, including nights with no orders."""
    stores = raw["stores"][raw["stores"]["night_enabled"]][["store_id", "city"]]
    dates = pd.DataFrame({"order_date": pd.date_range(C.LAUNCH, C.DATA_END)})
    grid = stores.merge(dates, how="cross")
    night = delivered[delivered["is_night"] & delivered["since_launch"]]
    counts = night.groupby(["store_id", "order_date"]).size().rename("orders").reset_index()
    grid = grid.merge(counts, how="left", on=["store_id", "order_date"]).fillna({"orders": 0})
    grid["orders"] = grid["orders"].astype(int)
    grid["night_store_cost"] = raw["costs"]["night_store_cost_per_store_per_night_inr"]
    grid["week"] = (grid["order_date"] - C.DATA_START).dt.days // 7 + 1
    return grid


def run(raw_dir=C.RAW_DIR, out_dir=C.PROCESSED_DIR):
    raw = load_raw(raw_dir)
    orders, refunds, log = clean_orders(raw)
    delivered = add_features(orders, refunds, raw)
    grid = store_night_grid(delivered, raw)
    out_dir.mkdir(parents=True, exist_ok=True)
    delivered.to_parquet(out_dir / "delivered_orders.parquet", index=False)
    refunds.to_parquet(out_dir / "refunds.parquet", index=False)
    orders[orders["status"] == "CANCELLED"].to_parquet(out_dir / "cancelled_orders.parquet", index=False)
    grid.to_parquet(out_dir / "store_nights.parquet", index=False)
    log.to_csv(out_dir / "cleaning_log.csv", index=False)
    return {"raw": raw, "orders": orders, "refunds": refunds, "delivered": delivered,
            "store_nights": grid, "log": log}
