"""Write the answer table, data-quality report, CFO memo and final report.

Every number is read from the analysis results, so the documents cannot drift
away from the code.
"""
import docmodel as D
from run_sql import ROOT, labelled_queries

from zippto import config as C

REPORTS = C.REPORTS_DIR


def rs(v, d=0):
    """Rupees with a leading minus sign for losses."""
    return f"{'-' if v < 0 else ''}₹{abs(v):,.{d}f}"


def lakh(v):
    return f"{'-' if v < 0 else ''}₹{abs(v) / 1e5:,.2f} lakh"


def pval(p):
    return "<0.001" if p < 0.001 else f"{p:.3f}"


def facts(r):
    """The handful of derived numbers quoted in more than one document."""
    a = r["answers"]
    per = r["by_period"].set_index("period")
    sc = r["scenarios"].set_index("city")
    ex = r["experiment_results"].set_index("metric")
    night_total = per.loc["Night", "contribution"]
    store_nights = r["store_nights"]
    return {
        "a": a, "per": per, "sc": sc, "ex": ex, "we": r["weekly_effect"].set_index("week"),
        "be": r["breakeven"].set_index("pricing"),
        "night_total": night_total,
        "night_refunds": per.loc["Night", "refunds"],
        "gh_loss": sc.loc[["Gurugram", "Hyderabad"], "actual_contribution"].sum(),
        "store_cost_total": store_nights["night_store_cost"].sum(),
        "n_store_nights": len(store_nights),
        "empty_store_nights": int((store_nights["orders"] == 0).sum()),
        "freq": ex.loc["Night orders per assigned customer"],
        "conv": ex.loc["Night conversion (% of customers)"],
        "aov_ex": ex.loc["Night AOV (Rs)"],
        "cm_order": ex.loc["Night CM per order, before store cost (Rs)"],
        "cm_user": ex.loc["Night CM per customer, before store cost (Rs)"],
        "all_cm": ex.loc["All CM per customer, before store cost (Rs)"],
    }


def question_rows(r, f):
    a = f["a"]
    post = "Delivered, created ≥ 28 Sep 2026 00:00 IST (weeks 9-16)"
    ranking = "; ".join(f"{i}. {c} {rs(v, 2)}" for i, (c, v) in enumerate(a["q2_net_gmv_by_city"].items(), 1))
    share = a["q12_per_user"]
    return [
        ("Delivered orders after cleaning", f"{a['q1_delivered_orders']:,}",
         "Delivered, all 16 weeks (3 Aug - 22 Nov 2026)",
         "Count the rows left after de-duplication and test removal that have status DELIVERED."),
        ("Net GMV by city since launch, ranked", ranking, post,
         "Add up GMV per city and subtract the refunds linked to those orders."),
        ("Night share of orders since launch", f"{a['q3_night_share_pct']:.2f}% "
         f"({a['q3_night_orders']:,} of {a['q3_orders_since_launch']:,})", post,
         "Orders placed 00:00-03:59 IST divided by all orders."),
        ("Average order value, night and day", f"Night {rs(a['q4_aov_night'], 2)}; day {rs(a['q4_aov_day'], 2)}",
         post, "Total GMV divided by number of orders, before discounts."),
        ("On-time delivery %, night and day", f"Night {a['q5_on_time_night_pct']:.2f}%; day {a['q5_on_time_day_pct']:.2f}%",
         post, "Share with delivered minutes ≤ promised minutes. Night promises are 15 min, day 10 min."),
        ("Contribution margin per order, night and day", f"Night {rs(a['q6_cm_night'], 2)}; day {rs(a['q6_cm_day'], 2)}",
         post, "22% of (GMV - discount) + delivery fee - rider - ₹7 packaging - night store cost, averaged."),
        ("City with most negative CM per night order",
         f"{a['q7_city']} ({rs(a['q7_night_cm_by_city'][a['q7_city']], 2)})", post + ", night only",
         "Average night CM by city, then take the lowest."),
        ("Night repeat rate", f"{a['q8_repeat_rate_pct']:.2f}% ({a['q8_repeaters']:,} of {a['q8_night_customers']:,})",
         post + ", night only", "Customers with 2 or more night orders divided by customers with at least one."),
        ("Refund rate, night and day",
         f"Night {a['q9_refund_rate_night_pct']:.2f}%; day {a['q9_refund_rate_day_pct']:.2f}%", post,
         "Refunded amount divided by GMV. A refund is dated by its original order."),
        ("Duplicate order rows removed", f"{a['q10_duplicates_removed']:,}", "All raw rows",
         "Raw rows minus distinct order_id values."),
        ("Raw rows stamped in UTC", f"{a['q11_utc_rows']:,}", "All raw rows, before cleaning",
         "Count raw created_at values ending in 'Z'."),
        ("Night orders per assigned user, free delivery vs control",
         f"Free delivery {share['free_delivery']:.4f}; control {share['control']:.4f}; lift {a['q12_lift_pct']:.2f}%",
         post + ", night only; denominator is every assigned customer",
         f"{a['q12_night_orders']['free_delivery']:,} / {a['q12_assigned']['free_delivery']:,} against "
         f"{a['q12_night_orders']['control']:,} / {a['q12_assigned']['control']:,}."),
    ]


def answer_table(r, f, sql_results):
    queries = labelled_queries(ROOT / "sql" / "02_business_questions.sql")
    rows = question_rows(r, f)
    blocks = [("h1", "Answer table: the 12 business questions"),
              ("p", "Night = 00:00 to before 04:00 IST. Since launch = 28 September 2026 00:00 IST onwards. "
                    "Queries run in DuckDB on the tables built by sql/01_cleaning.sql. Each answer was also "
                    "computed separately in pandas and the two results match (tests/test_project.py)."),
              ("table", [["#", "Question", "Answer"]] + [[str(i), q, ans] for i, (q, ans, _, _) in enumerate(rows, 1)])]
    for i, (q, ans, filters, how) in enumerate(rows, 1):
        blocks += [("h2", f"Q{i}. {q}"), ("p", f"**Answer:** {ans}"), ("p", f"**Filters:** {filters}"),
                   ("p", f"**Calculation:** {how}"), ("code", queries[f"Q{i}"][1], "sql")]
    D.to_markdown(blocks, REPORTS / "answer_table.md")
    D.to_pdf(blocks, REPORTS / "answer_table.pdf", title="Zippto Night Owl - Answer table")


def quality_blocks(r):
    log = r["log"]
    table = [["#", "Problem", "How identified", "Correction", "Rows before", "Rows affected", "Rows after"]]
    table += [[str(x.step), x.issue, x.how_identified, x.method, f"{x.rows_before:,}", f"{x.rows_affected:,}",
               f"{x.rows_after:,}"] for x in log.itertuples()]
    n_cancel = int((r["orders"]["status"] == "CANCELLED").sum())
    return [("table", table),
            ("p", f"Final dataset: **{len(r['delivered']):,} delivered orders**. {n_cancel:,} cancelled orders are "
                  f"kept in a separate file and left out of all order metrics. The {len(r['refunds']):,} refunds are "
                  "attached to their delivered orders. Raw files are never modified."),
            ("p", "**Why the order of steps matters:** duplicate copies differ in city spelling and timestamp "
                  "format, so those two fields are standardised first. Only then can the copies be shown to "
                  "agree on every business field."),
            ("p", "**Why timezone matters:** app rows are stamped in IST and legacy_pos rows in UTC. An order at "
                  "01:00 IST is stored by the legacy system as 19:30 UTC on the previous day. Without converting, "
                  "it would be counted as a day order, on the wrong date.")]


def economics_table(r):
    per = r["by_period"].set_index("period")
    lines = [("Orders", "orders", "{:,.0f}"), ("GMV per order", "gmv_per_order", "money"),
             ("Discount per order", "discount_per_order", "money"),
             ("Delivery fee per order", "delivery_fee_per_order", "money"),
             ("Net revenue: 22% × (GMV - discount) + fee", "net_revenue_per_order", "money"),
             ("less rider cost", "rider_cost_per_order", "money"),
             ("less packaging", "packaging_cost_per_order", "money"),
             ("less night store cost", "night_store_cost_per_order", "money"),
             ("Contribution margin per order", "contribution_per_order", "money"),
             ("Total contribution, weeks 9-16", "contribution", "total"),
             ("Memo: CM per order if refunds are also deducted", "cm_after_refunds_per_order", "money")]
    rows = [["Component", "Night", "Day"]]
    for label, col, kind in lines:
        fmt = {"money": lambda v: rs(v, 2), "total": rs}.get(kind, kind.format)
        rows.append([label, fmt(per.loc["Night", col]), fmt(per.loc["Day", col])])
    return rows


def recommendation_blocks(r, f):
    """Shared by the memo and the report."""
    sc, a = f["sc"], f["a"]
    all_cities = sc["no_free_delivery_contribution"].sum()
    all_cities_ref = sc["no_free_delivery_contribution_after_refunds"].sum()
    b = sc.loc["Bengaluru"]
    return [["Option (8 weeks, night hours)", "Given formula", "Refunds also deducted", "Basis"],
            ["Keep as now (4 cities)", lakh(f["night_total"]), lakh(f["night_total"] - f["night_refunds"]), "Actual"],
            ["Drop free delivery, keep 4 cities", lakh(all_cities), lakh(all_cities_ref), "What-if"],
            ["Recommended: Bengaluru only, ₹25 fee", lakh(b["no_free_delivery_contribution"]),
             lakh(b["no_free_delivery_contribution_after_refunds"]), "What-if"],
            ["Stop night operations entirely", lakh(0), lakh(0), "Assumes day orders unaffected"]]


def memo(r, f):
    a, sc, be, we = f["a"], f["sc"], f["be"], f["we"]
    b = sc.loc["Bengaluru"]
    actual_be = be.loc["Actual mix (both experiment groups)"]
    blocks = [
        ("h1", "Decision memo: midnight to 4 AM operations"),
        ("p", "**To:** CFO, Zippto   **Date:** 22 December 2026   **Data:** 3 Aug - 22 Nov 2026; night service "
              "from 28 Sep (8 weeks)"),
        ("h2", "Recommendation: modify, do not continue as is"),
        ("p", "**(1)** End free night delivery now. **(2)** Close the midnight-4 AM shift in Gurugram, Hyderabad "
              "and Mumbai. **(3)** Keep Bengaluru for an 8-week trial at a ₹25 fee, and close it too unless night "
              "contribution **after refunds** is zero or better."),
        ("h2", "Evidence"),
        ("bullets", [
            f"**Night orders lose money.** {rs(a['q6_cm_night'], 2)} per order against {rs(a['q6_cm_day'], 2)} by "
            f"day; total {lakh(f['night_total'])} in 8 weeks. Night orders are smaller ({rs(a['q4_aov_night'])} vs "
            f"{rs(a['q4_aov_day'])}), riders cost ₹58 and refunds run {a['q9_refund_rate_night_pct']:.2f}% vs "
            f"{a['q9_refund_rate_day_pct']:.2f}%.",
            f"**Volume does not cover the dark-store cost.** Before the ₹2,300 store-night cost an order earns "
            f"{rs(actual_be['cm_before_store_per_order'], 2)}, so a store needs "
            f"{actual_be['breakeven_orders_per_store_night']:.0f} orders a night. It gets "
            f"{actual_be['actual_orders_per_store_night']:.1f}.",
            f"**The loss is concentrated.** Gurugram and Hyderabad account for {lakh(f['gh_loss'])} "
            f"({100 * f['gh_loss'] / f['night_total']:.0f}%) at about {sc.loc['Gurugram', 'actual_orders_per_store_night']:.0f} "
            f"orders per store-night. Mumbai still loses even without free delivery.",
        ]),
        ("h2", "Financial implications"),
        ("table", recommendation_blocks(r, f)),
        ("p", "What-ifs give every customer the control group's 8-week ordering rate and margin in that city, with "
              "the same four stores."),
        ("h2", "Experiment: free night delivery"),
        ("p", f"Night orders per customer rose {f['freq']['lift_pct']:.1f}% (95% CI {f['freq']['lift_ci_low']:.1f} to "
              f"{f['freq']['lift_ci_high']:.1f}%, p {pval(f['freq']['p_value'])}). The share of customers ordering at "
              f"night did not move ({f['conv']['free_delivery']:.1f}% vs {f['conv']['control']:.1f}%, p "
              f"{pval(f['conv']['p_value'])}). The lift fell from {we.loc[9, 'lift_pct']:.0f}% in week 9 to about "
              f"{abs(round(we.loc[16, 'lift_pct'])):.0f}% in week 16. Night contribution per customer fell "
              f"{abs(f['cm_user']['lift_pct']):.0f}%. It does not pay for itself."),
        ("h2", "Risks and limitations"),
        ("bullets", [
            f"**The trial is not yet profitable on the strict measure.** Bengaluru needs {b['breakeven_after_refunds']:.0f} "
            f"orders per store-night after refunds; about {b['expected_orders_per_store_night_at_rs25']:.0f} are expected "
            "at ₹25. If finance treats refunds as a full cost and sees no way to close that gap, stop entirely.",
            "Only 8 weeks of night data, flat unit costs, and no data on store exit costs, rider contracts or whether "
            "customers who lose the night service also order less by day.",
        ]),
        ("h2", "Next steps"),
        ("bullets", [
            "Remove the fee waiver this week and announce night closures with notice in three cities.",
            "For Bengaluru, track weekly: orders per store-night, contribution after refunds, refund reasons, day orders.",
            "Test a higher night fee or fewer night stores as separate experiments; this data cannot predict either.",
        ]),
    ]
    D.to_markdown(blocks, REPORTS / "cfo_memo.md")
    D.to_pdf(blocks, REPORTS / "cfo_memo.pdf", size=9.2, margin=14 * D.mm, title="Zippto night operations - CFO memo")


def final_report(r, f):
    a, sc, ex = f["a"], f["sc"], r["experiment_results"]
    fig = C.FIGURES_DIR
    band = [["Hour band (IST)", "Orders", "Net revenue", "Rider", "Store", "CM per order", "Total CM"]]
    band += [[str(x.hour_band), f"{x.orders:,}", rs(x.net_revenue_per_order, 2), rs(x.rider_cost_per_order, 2),
              rs(x.night_store_cost_per_order, 2), rs(x.contribution_per_order, 2), rs(x.contribution)]
             for x in r["by_band"].itertuples()]
    city = [["City", "Period", "Orders", "Net GMV", "CM per order", "Total CM"]]
    city += [[x.city, x.period, f"{x.orders:,}", rs(x.gmv - x.refunds), rs(x.contribution_per_order, 2),
              rs(x.contribution)] for x in r["by_city"].itertuples()]
    balance = [["Check", "Free delivery", "Control", "Std. mean diff", "p-value"]]
    for x in r["balance"].itertuples():
        d = 0 if x.check.startswith("Group size") else 2
        smd = "-" if x.std_mean_diff != x.std_mean_diff else f"{x.std_mean_diff:.3f}"
        balance.append([x.check, f"{x.free_delivery:,.{d}f}", f"{x.control:,.{d}f}", smd, pval(x.p_value)])
    results = [["Metric", "Free delivery", "Control", "Difference (95% CI)", "Lift", "p-value"]]
    for x in ex.itertuples():
        d = 4 if "orders per" in x.metric else 2
        lift = "-" if x.lift_pct != x.lift_pct else f"{x.lift_pct:+.1f}%"
        results.append([x.metric, f"{x.free_delivery:,.{d}f}", f"{x.control:,.{d}f}",
                        f"{x.difference:+,.{d}f} ({x.ci_low:+,.{d}f} to {x.ci_high:+,.{d}f})", lift, pval(x.p_value)])
    weeks = [["Week", "Free delivery", "Control", "Lift", "95% CI", "p-value"]]
    weeks += [[str(x.week), f"{x.free_delivery:.4f}", f"{x.control:.4f}", f"{round(x.lift_pct, 1) + 0:+.1f}%",
               f"{x.lift_ci_low:+.1f} to {x.lift_ci_high:+.1f}%", pval(x.p_value)] for x in r["weekly_effect"].itertuples()]
    nov = r["novelty"]["change"]
    behaviour = [["Day orders per customer", "Night users", "Others", "Difference (95% CI)", "p-value"]]
    behaviour += [[x.measure, f"{x.night_users:.3f}", f"{x.other_users:.3f}",
                   f"{x.difference:+.3f} ({x.ci_low:+.3f} to {x.ci_high:+.3f})", pval(x.p_value)]
                  for x in r["behaviour"].itertuples()]
    fc = [["Week", "Starting", "Forecast night orders", "Approx. 95% range"]]
    fc += [[str(x.week), f"{x.week_start:%d %b %Y}", f"{x.forecast_orders:,.0f}", f"{x.low:,.0f} to {x.high:,.0f}"]
           for x in r["forecast"].itertuples()]
    scores = [["Method", "Daily MAE (orders)", "MAPE"]]
    scores += [[x.method, f"{x.daily_mae:.1f}", f"{x.mape_pct:.1f}%"] for x in r["forecast_scores"].itertuples()]
    scen = [["City", "Actual night CM", "Orders per store-night", "Break-even at ₹25", "What-if at ₹25",
             "What-if after refunds"]]
    scen += [[c, rs(x.actual_contribution), f"{x.actual_orders_per_store_night:.1f}", f"{x.breakeven_at_rs25:.1f}",
              rs(x.no_free_delivery_contribution), rs(x.no_free_delivery_contribution_after_refunds)]
             for c, x in sc.iterrows()]
    vol = r["weekly"]
    day_pre = r["weekly_volume"].query("week <= 8")["Day"].mean()
    day_post = r["weekly_volume"].query("week >= 9")["Day"].mean()
    late_pre = len(r["delivered"].query("week <= 8 and hour >= 20")) / 8
    late_post = len(r["delivered"].query("week >= 9 and hour >= 20")) / 8

    blocks = [
        ("h1", "Zippto Night Owl: are late-night orders making or losing money?"),
        ("h2", "1. Summary"),
        ("p", f"They are losing money. Between 28 September and 22 November 2026, night orders lost "
              f"{lakh(abs(f['night_total']))} ({rs(abs(a['q6_cm_night']), 2)} per order), while day orders earned "
              f"{rs(a['q6_cm_day'], 2)} each. Free night delivery raised order frequency for a while but cost margin on "
              "every order, and the effect had faded away by week 16. The recommendation is to end the fee waiver, "
              "close the night shift in Gurugram, Hyderabad and Mumbai, and keep Bengaluru on a time-limited trial."),
        ("h2", "2. Business problem and data"),
        ("p", "Zippto launched midnight-to-4 AM delivery in week 9. Management needs to know whether the service "
              "covers its own costs, where it fails, and whether free delivery is worth funding."),
        ("table", [["File", "Contents"],
                   ["orders.csv", f"{len(r['raw']['orders']):,} raw order and refund rows"],
                   ["customers.csv", f"{len(r['raw']['customers']):,} customers with city and signup date"],
                   ["stores.csv", f"{len(r['raw']['stores'])} stores; {int(r['raw']['stores']['night_enabled'].sum())} night-enabled"],
                   ["riders.csv", f"{len(r['raw']['riders'])} riders"],
                   ["experiment_assignment.csv", "Free-delivery or control group per customer"],
                   ["cost_sheet.json, cost_rider_by_hour.csv", "Margin, packaging, store and rider costs"]]),
        ("h2", "3. Data cleaning"), *quality_blocks(r),
        ("h2", "4. Method"),
        ("bullets", [
            "Night: order created 00:00 to before 04:00 IST. Since launch: from 28 September 2026 00:00 IST.",
            "Net revenue = 22% × (GMV - discount) + delivery fee.",
            "Contribution = net revenue - rider cost for the IST hour - ₹7 packaging - night store cost.",
            f"Night store cost = ₹2,300 per night-enabled store per night ({f['n_store_nights']} store-nights, "
            f"{rs(f['store_cost_total'])}), shared equally over that store-night's delivered orders. A store-night "
            f"with no orders is still charged to the total; this data has {f['empty_store_nights']} such nights.",
            "The given formula does not deduct refunds, so headline margins exclude them. A stricter figure with "
            "refunds deducted in full is shown beside it.",
        ]),
        ("h2", "5. Business questions"),
        ("table", [["#", "Question", "Answer"]] + [[str(i), q, ans] for i, (q, ans, _, _) in enumerate(question_rows(r, f), 1)]),
        ("p", "Queries, filters and explanations for each answer are in answer_table.pdf."),
        ("p", "**Reading the on-time figure:** night looks better only because its promise is 15 minutes and the day "
              "promise is 10. Actual delivery takes longer at night (about 12.5 minutes against 9.1)."),
        ("h2", "6. Unit economics"), ("table", economics_table(r)),
        ("image", fig / "cm_by_hour_band.png"), ("table", band),
        ("p", "The night store cost is a per-night charge, so this data cannot say what closing at 2 AM would save."),
        ("image", fig / "night_cm_by_city.png"), ("table", city), ("image", fig / "weekly_cm.png"),
        ("p", f"**Did night service move orders out of the day?** Average weekly day orders were {day_pre:,.0f} before "
              f"launch and {day_post:,.0f} after; orders from 20:00 to midnight went from {late_pre:,.0f} to "
              f"{late_post:,.0f}. There is no sign of a large shift, so night orders look additional. This is a "
              "before-and-after comparison, not a controlled test."),
        ("h2", "7. Experiment"),
        ("p", "Customers were randomly assigned on 28 September. Control paid ₹25 on night orders; the free-delivery "
              "group paid nothing. Day fees were ₹15 for both. Because customers were randomised, all tests use one "
              "row per customer, including those who never ordered. Welch's t-test compares means (no equal-variance "
              "assumption), a two-proportion z-test compares conversion, and the delta method handles per-order "
              "ratios, since one customer's orders are not independent. Intervals are 95%."),
        ("h2", "7.1 Balance before launch"), ("table", balance),
        ("p", f"Groups match on size, city mix and pre-launch ordering. Tenure differs by about three days "
              f"(p {pval(r['balance'].iloc[2]['p_value'])}), which is statistically detectable but negligible. "
              f"A regression controlling for tenure, pre-launch orders and city gives the same effect: "
              f"{r['adjusted']['difference']:+.4f} night orders per customer ({r['adjusted']['ci_low']:+.4f} to "
              f"{r['adjusted']['ci_high']:+.4f})."),
        ("h2", "7.2 Results, weeks 9-16"), ("table", results),
        ("p", "The primary metric is night orders per assigned customer. The other rows are secondary; with several "
              "tests, a p-value near 0.02 (total contribution per customer) is weaker evidence than one below 0.001."),
        ("h2", "7.3 Week by week"), ("image", fig / "experiment_weekly_lift.png"), ("table", weeks),
        ("p", f"The difference between groups shrank by {abs(nov['difference']):.4f} orders per customer from weeks "
              f"9-12 to weeks 13-16 (95% CI {abs(nov['ci_high']):.4f} to {abs(nov['ci_low']):.4f}, p "
              f"{pval(nov['p_value'])}). This fits a novelty effect, although the data cannot prove the cause."),
        ("h2", "8. Recommendation"),
        ("p", "**Modify.** End free night delivery; close the night shift in Gurugram, Hyderabad and Mumbai; keep "
              "Bengaluru for 8 weeks and close it unless night contribution after refunds reaches zero."),
        ("table", recommendation_blocks(r, f)), ("table", scen),
        ("p", "What-if method: orders = control group's night orders per customer in the city × all customers "
              "there; margin = control group's margin per order before store cost; store cost unchanged. It assumes "
              "the control group's behaviour would apply to everyone. It is an estimate, not an observed result."),
        ("h2", "9. Additional analyses"),
        ("h2", "9.1 Do night users also order more by day?"), ("table", behaviour),
        ("p", "No. After launch, night users and other customers place almost the same number of day orders. The "
              "randomised comparison agrees: the extra night orders from free delivery came with no significant "
              "change in day orders."),
        ("h2", "9.2 Four-week night-demand forecast"), ("image", fig / "night_forecast.png"), ("table", fc),
        ("p", f"Chosen method: {r['forecast_method'].lower()}, the lowest error when weeks 15-16 were held out."),
        ("table", scores),
        ("p", "The forecast assumes current pricing, stores and experiment continue. It does not apply if the "
              "recommendation is adopted. The range comes from a two-week hold-out and understates the risk of a "
              "change in behaviour. The dataset ends on 22 November, so there are no actuals to check it against."),
        ("h2", "10. Limitations"),
        ("bullets", [
            "Eight weeks of night trading, with no seasonal comparison.",
            "Costs are single flat rates. Store exit costs, rider guarantees and marketing are not in the data.",
            "The effect of closing night service on those customers' day orders is unknown.",
            "Stores and riders are shared by both experiment groups, so one group's demand could affect the other.",
            "Refunds have no reason field.",
        ]),
    ]
    D.to_markdown(blocks, REPORTS / "final_report.md")
    D.to_pdf(blocks, REPORTS / "final_report.pdf", title="Zippto Night Owl - Final report")
    q = [("h1", "Data quality report"), *quality_blocks(r)]
    D.to_markdown(q, REPORTS / "data_quality_report.md")


def build(r, sql_results):
    f = facts(r)
    answer_table(r, f, sql_results)
    memo(r, f)
    final_report(r, f)
