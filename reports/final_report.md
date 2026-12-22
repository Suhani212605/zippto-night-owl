# Zippto Night Owl: are late-night orders making or losing money?

## 1. Summary

They are losing money. Between 28 September and 22 November 2026, night orders lost ₹6.32 lakh (₹21.52 per order), while day orders earned ₹97.17 each. Free night delivery raised order frequency for a while but cost margin on every order, and the effect had faded away by week 16. The recommendation is to end the fee waiver, close the night shift in Gurugram, Hyderabad and Mumbai, and keep Bengaluru on a time-limited trial.

## 2. Business problem and data

Zippto launched midnight-to-4 AM delivery in week 9. Management needs to know whether the service covers its own costs, where it fails, and whether free delivery is worth funding.

| File | Contents |
|---|---|
| orders.csv | 340,249 raw order and refund rows |
| customers.csv | 42,000 customers with city and signup date |
| stores.csv | 28 stores; 16 night-enabled |
| riders.csv | 240 riders |
| experiment_assignment.csv | Free-delivery or control group per customer |
| cost_sheet.json, cost_rider_by_hour.csv | Margin, packaging, store and rider costs |

## 3. Data cleaning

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

## 4. Method

- Night: order created 00:00 to before 04:00 IST. Since launch: from 28 September 2026 00:00 IST.
- Net revenue = 22% × (GMV - discount) + delivery fee.
- Contribution = net revenue - rider cost for the IST hour - ₹7 packaging - night store cost.
- Night store cost = ₹2,300 per night-enabled store per night (896 store-nights, ₹2,060,800), shared equally over that store-night's delivered orders. A store-night with no orders is still charged to the total; this data has 0 such nights.
- The given formula does not deduct refunds, so headline margins exclude them. A stricter figure with refunds deducted in full is shown beside it.

## 5. Business questions

| # | Question | Answer |
|---|---|---|
| 1 | Delivered orders after cleaning | 316,981 |
| 2 | Net GMV by city since launch, ranked | 1. Bengaluru ₹32,123,771.74; 2. Mumbai ₹29,164,027.49; 3. Gurugram ₹17,017,372.66; 4. Hyderabad ₹16,815,852.52 |
| 3 | Night share of orders since launch | 16.89% (29,343 of 173,726) |
| 4 | Average order value, night and day | Night ₹475.08; day ₹575.30 |
| 5 | On-time delivery %, night and day | Night 80.31%; day 66.58% |
| 6 | Contribution margin per order, night and day | Night -₹21.52; day ₹97.17 |
| 7 | City with most negative CM per night order | Hyderabad (-₹52.14) |
| 8 | Night repeat rate | 85.72% (7,687 of 8,968) |
| 9 | Refund rate, night and day | Night 2.72%; day 1.81% |
| 10 | Duplicate order rows removed | 3,702 |
| 11 | Raw rows stamped in UTC | 102,224 |
| 12 | Night orders per assigned user, free delivery vs control | Free delivery 0.7467; control 0.6501; lift 14.85% |

Queries, filters and explanations for each answer are in answer_table.pdf.

**Reading the on-time figure:** night looks better only because its promise is 15 minutes and the day promise is 10. Actual delivery takes longer at night (about 12.5 minutes against 9.1).

## 6. Unit economics

| Component | Night | Day |
|---|---|---|
| Orders | 29,343 | 144,383 |
| GMV per order | ₹475.08 | ₹575.30 |
| Discount per order | ₹10.84 | ₹11.73 |
| Delivery fee per order | ₹11.58 | ₹15.00 |
| Net revenue: 22% × (GMV - discount) + fee | ₹113.71 | ₹138.99 |
| less rider cost | ₹58.00 | ₹34.81 |
| less packaging | ₹7.00 | ₹7.00 |
| less night store cost | ₹70.23 | ₹0.00 |
| Contribution margin per order | -₹21.52 | ₹97.17 |
| Total contribution, weeks 9-16 | -₹631,513 | ₹14,030,314 |
| Memo: CM per order if refunds are also deducted | -₹34.44 | ₹86.76 |

![chart](figures/cm_by_hour_band.png)

| Hour band (IST) | Orders | Net revenue | Rider | Store | CM per order | Total CM |
|---|---|---|---|---|---|---|
| 00-04 | 29,343 | ₹113.71 | ₹58.00 | ₹70.23 | -₹21.52 | -₹631,513 |
| 04-08 | 4,329 | ₹139.44 | ₹34.00 | ₹0.00 | ₹98.44 | ₹426,167 |
| 08-12 | 26,216 | ₹138.48 | ₹34.00 | ₹0.00 | ₹97.48 | ₹2,555,447 |
| 12-16 | 30,504 | ₹139.88 | ₹34.00 | ₹0.00 | ₹98.88 | ₹3,016,194 |
| 16-20 | 43,957 | ₹138.48 | ₹34.00 | ₹0.00 | ₹97.48 | ₹4,284,814 |
| 20-24 | 39,377 | ₹139.15 | ₹36.98 | ₹0.00 | ₹95.17 | ₹3,747,692 |

The night store cost is a per-night charge, so this data cannot say what closing at 2 AM would save.

![chart](figures/night_cm_by_city.png)

| City | Period | Orders | Net GMV | CM per order | Total CM |
|---|---|---|---|---|---|
| Bengaluru | Day | 48,679 | ₹27,450,951 | ₹96.98 | ₹4,721,095 |
| Bengaluru | Night | 10,070 | ₹4,672,821 | -₹1.77 | -₹17,816 |
| Gurugram | Day | 25,770 | ₹14,615,218 | ₹97.63 | ₹2,515,802 |
| Gurugram | Night | 5,239 | ₹2,402,155 | -₹50.65 | -₹265,380 |
| Hyderabad | Day | 25,581 | ₹14,453,825 | ₹97.14 | ₹2,484,849 |
| Hyderabad | Night | 5,061 | ₹2,362,028 | -₹52.14 | -₹263,896 |
| Mumbai | Day | 44,353 | ₹25,039,875 | ₹97.14 | ₹4,308,567 |
| Mumbai | Night | 8,973 | ₹4,124,152 | -₹9.41 | -₹84,422 |

![chart](figures/weekly_cm.png)

**Did night service move orders out of the day?** Average weekly day orders were 17,907 before launch and 18,048 after; orders from 20:00 to midnight went from 4,897 to 4,922. There is no sign of a large shift, so night orders look additional. This is a before-and-after comparison, not a controlled test.

## 7. Experiment

Customers were randomly assigned on 28 September. Control paid ₹25 on night orders; the free-delivery group paid nothing. Day fees were ₹15 for both. Because customers were randomised, all tests use one row per customer, including those who never ordered. Welch's t-test compares means (no equal-variance assumption), a two-proportion z-test compares conversion, and the delta method handles per-order ratios, since one customer's orders are not independent. Intervals are 95%.

## 7.1 Balance before launch

| Check | Free delivery | Control | Std. mean diff | p-value |
|---|---|---|---|---|
| Orders per customer, weeks 1-8 | 3.41 | 3.41 | -0.002 | 0.826 |
| GMV per customer, weeks 1-8 (Rs) | 1,961.78 | 1,972.91 | -0.006 | 0.534 |
| Days since signup at launch | 253.62 | 256.57 | -0.026 | 0.009 |
| % of customers in Bengaluru | 34.39 | 34.06 | 0.007 | 0.492 |
| % of customers in Gurugram | 17.67 | 18.17 | -0.013 | 0.492 |
| % of customers in Hyderabad | 17.67 | 17.85 | -0.005 | 0.492 |
| % of customers in Mumbai | 30.27 | 29.92 | 0.008 | 0.492 |
| Group size (sample ratio vs 50:50) | 21,098 | 20,902 | - | 0.339 |

Groups match on size, city mix and pre-launch ordering. Tenure differs by about three days (p 0.009), which is statistically detectable but negligible. A regression controlling for tenure, pre-launch orders and city gives the same effect: +0.0968 night orders per customer (+0.0672 to +0.1265).

## 7.2 Results, weeks 9-16

| Metric | Free delivery | Control | Difference (95% CI) | Lift | p-value |
|---|---|---|---|---|---|
| Night conversion (% of customers) | 21.53 | 21.18 | +0.35 (-0.43 to +1.14) | +1.7% | 0.377 |
| Night orders per assigned customer | 0.7467 | 0.6501 | +0.0966 (+0.0670 to +0.1262) | +14.9% | <0.001 |
| Night AOV (Rs) | 475.54 | 474.54 | +0.99 (-4.21 to +6.19) | +0.2% | 0.708 |
| Night CM per order, before store cost (Rs) | 37.26 | 61.99 | -24.73 (-25.87 to -23.59) | -39.9% | <0.001 |
| Night CM per order, fully loaded (Rs) | -32.91 | -8.31 | -24.60 (-26.17 to -23.03) | - | <0.001 |
| Night CM per customer, before store cost (Rs) | 27.82 | 40.30 | -12.48 (-14.16 to -10.80) | -31.0% | <0.001 |
| Day orders per customer | 3.4539 | 3.4213 | +0.0326 (-0.0260 to +0.0912) | +1.0% | 0.275 |
| All orders per customer since launch | 4.2006 | 4.0714 | +0.1292 (+0.0635 to +0.1949) | +3.2% | <0.001 |
| All CM per customer, before store cost (Rs) | 364.37 | 371.84 | -7.47 (-13.77 to -1.16) | -2.0% | 0.020 |

The primary metric is night orders per assigned customer. The other rows are secondary; with several tests, a p-value near 0.02 (total contribution per customer) is weaker evidence than one below 0.001.

## 7.3 Week by week

![chart](figures/experiment_weekly_lift.png)

| Week | Free delivery | Control | Lift | 95% CI | p-value |
|---|---|---|---|---|---|
| 9 | 0.1084 | 0.0794 | +36.6% | +27.0 to +46.9% | <0.001 |
| 10 | 0.1003 | 0.0789 | +27.2% | +18.2 to +36.8% | <0.001 |
| 11 | 0.0954 | 0.0851 | +12.0% | +4.1 to +20.6% | 0.002 |
| 12 | 0.0904 | 0.0790 | +14.4% | +6.2 to +23.2% | <0.001 |
| 13 | 0.0883 | 0.0801 | +10.2% | +2.2 to +18.8% | 0.011 |
| 14 | 0.0917 | 0.0815 | +12.5% | +4.5 to +21.1% | 0.002 |
| 15 | 0.0880 | 0.0819 | +7.5% | -0.4 to +15.9% | 0.062 |
| 16 | 0.0842 | 0.0843 | +0.0% | -7.2 to +7.7% | 0.994 |

The difference between groups shrank by 0.0477 orders per customer from weeks 9-12 to weeks 13-16 (95% CI 0.0317 to 0.0637, p <0.001). This fits a novelty effect, although the data cannot prove the cause.

## 8. Recommendation

**Modify.** End free night delivery; close the night shift in Gurugram, Hyderabad and Mumbai; keep Bengaluru for 8 weeks and close it unless night contribution after refunds reaches zero.

| Option (8 weeks, night hours) | Given formula | Refunds also deducted | Basis |
|---|---|---|---|
| Keep as now (4 cities) | -₹6.32 lakh | -₹10.11 lakh | Actual |
| Drop free delivery, keep 4 cities | -₹3.68 lakh | -₹7.23 lakh | What-if |
| Recommended: Bengaluru only, ₹25 fee | ₹0.75 lakh | -₹0.55 lakh | What-if |
| Stop night operations entirely | ₹0.00 lakh | ₹0.00 lakh | Assumes day orders unaffected |

| City | Actual night CM | Orders per store-night | Break-even at ₹25 | What-if at ₹25 | What-if after refunds |
|---|---|---|---|---|---|
| Bengaluru | -₹17,816 | 45.0 | 37.2 | ₹75,430 | -₹55,433 |
| Gurugram | -₹265,380 | 23.4 | 37.7 | -₹226,502 | -₹291,421 |
| Hyderabad | -₹263,896 | 22.6 | 36.3 | -₹210,871 | -₹258,490 |
| Mumbai | -₹84,422 | 40.1 | 37.1 | -₹6,086 | -₹117,197 |

What-if method: orders = control group's night orders per customer in the city × all customers there; margin = control group's margin per order before store cost; store cost unchanged. It assumes the control group's behaviour would apply to everyone. It is an estimate, not an observed result.

## 9. Additional analyses

## 9.1 Do night users also order more by day?

| Day orders per customer | Night users | Others | Difference (95% CI) | p-value |
|---|---|---|---|---|
| Day orders, weeks 1-8 (pre-launch) | 3.454 | 3.399 | +0.055 (-0.016 to +0.126) | 0.130 |
| Day orders, weeks 9-16 | 3.439 | 3.437 | +0.002 (-0.069 to +0.073) | 0.960 |
| Change in day orders | -0.015 | 0.038 | -0.053 (-0.114 to +0.008) | 0.089 |

No. After launch, night users and other customers place almost the same number of day orders. The randomised comparison agrees: the extra night orders from free delivery came with no significant change in day orders.

## 9.2 Four-week night-demand forecast

![chart](figures/night_forecast.png)

| Week | Starting | Forecast night orders | Approx. 95% range |
|---|---|---|---|
| 17 | 23 Nov 2026 | 3,570 | 3,446 to 3,694 |
| 18 | 30 Nov 2026 | 3,570 | 3,446 to 3,694 |
| 19 | 07 Dec 2026 | 3,570 | 3,446 to 3,694 |
| 20 | 14 Dec 2026 | 3,570 | 3,446 to 3,694 |

Chosen method: weekday average, last 4 weeks, the lowest error when weeks 15-16 were held out.

| Method | Daily MAE (orders) | MAPE |
|---|---|---|
| Weekday average, last 4 weeks | 18.3 | 3.7% |
| Repeat last week | 19.4 | 3.9% |
| Linear trend + weekday | 23.6 | 4.6% |

The forecast assumes current pricing, stores and experiment continue. It does not apply if the recommendation is adopted. The range comes from a two-week hold-out and understates the risk of a change in behaviour. The dataset ends on 22 November, so there are no actuals to check it against.

## 10. Limitations

- Eight weeks of night trading, with no seasonal comparison.
- Costs are single flat rates. Store exit costs, rider guarantees and marketing are not in the data.
- The effect of closing night service on those customers' day orders is unknown.
- Stores and riders are shared by both experiment groups, so one group's demand could affect the other.
- Refunds have no reason field.
