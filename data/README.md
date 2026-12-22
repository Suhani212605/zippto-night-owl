# Data

The dataset is not included in the repository. Get it in either way:

    python scripts/download_data.py                      # downloads and unpacks
    python scripts/download_data.py path/to/dataset.zip  # if you already have the zip

`data/raw/` must then contain: orders.csv, customers.csv, stores.csv, riders.csv,
experiment_assignment.csv, cost_sheet.json and cost_rider_by_hour.csv. These files are never modified.

`python run_pipeline.py` writes the cleaned dataset to `data/processed/`:

| File | Contents |
|---|---|
| delivered_orders.parquet | One row per delivered order, with IST time, refund, group and cost columns |
| refunds.parquet | Refund rows linked to their parent order |
| cancelled_orders.parquet | Cancelled orders (kept, not used in metrics) |
| store_nights.parquet | Every night-enabled store x every night since launch |
| cleaning_log.csv | Row counts for each cleaning step |

## Columns in orders.csv

| Column | Meaning |
|---|---|
| order_id | Order identifier; refund rows add `-R` |
| customer_id, store_id, rider_id | Links to the dimension files |
| city | City of the order (spelled inconsistently in the raw file) |
| created_at | Order time: UTC with `Z` (legacy_pos) or IST (app) |
| source_system | `app` or `legacy_pos` |
| status | DELIVERED, CANCELLED or REFUNDED |
| gmv | Order value in rupees; negative on refund rows |
| discount, delivery_fee | Rupees |
| promo_code | SAVE15, NIGHT15 or blank |
| promised_minutes, delivered_minutes | Delivery promise and actual time |
| is_test | True for QA test orders |
