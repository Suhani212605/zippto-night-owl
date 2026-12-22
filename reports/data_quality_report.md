# Data quality report

| # | Problem | How identified | Correction | Rows before | Rows affected | Rows after |
|---|---|---|---|---|---|---|
| 1 | Inconsistent city spellings | 13 distinct values for 4 cities (aliases, lower case, trailing spaces) | Trim, lower-case and map each alias to one official name | 340,249 | 102,359 | 340,249 |
| 2 | Mixed UTC and IST timestamps | legacy_pos rows end in 'Z' (UTC); app rows have no suffix (IST) | Add 5 h 30 min to UTC rows; keep IST rows as they are | 340,249 | 102,224 | 340,249 |
| 3 | Duplicate order rows | Same order_id appears twice (1,133 are byte-identical; the rest differ only in city spelling or timestamp format) | Confirm both copies agree after steps 1-2, then keep one row per order_id | 340,249 | 3,702 | 336,547 |
| 4 | Test orders | is_test = True (all belong to customer C_TEST_QA with GMV of Rs 1) | Remove | 336,547 | 900 | 335,647 |
| 5 | Missing or invalid values | 18,666 blank delivered_minutes (all cancelled or refund rows); blank promo_code means no promo; 0 invalid amounts or unknown store/rider/customer keys | No change needed: the blanks are expected for those row types | 335,647 | 0 | 335,647 |
| 6 | Refunds stored as negative rows | status = REFUNDED, negative GMV, order_id = original id + '-R', stamped 6 h after the order | Move to a refunds table and attach the amount to the original order, so it is dated by the order and not by the refund | 335,647 | 10,005 | 325,642 |

Final dataset: **316,981 delivered orders**. 8,661 cancelled orders are kept in a separate file and left out of all order metrics. The 10,005 refunds are attached to their delivered orders. Raw files are never modified.

**Why the order of steps matters:** duplicate copies differ in city spelling and timestamp format, so those two fields are standardised first. Only then can the copies be shown to agree on every business field.

**Why timezone matters:** app rows are stamped in IST and legacy_pos rows in UTC. An order at 01:00 IST is stored by the legacy system as 19:30 UTC on the previous day. Without converting, it would be counted as a day order, on the wrong date.
