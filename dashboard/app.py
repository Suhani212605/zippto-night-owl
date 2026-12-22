"""Zippto Night Owl dashboard.   Run from the project root:  streamlit run dashboard/app.py"""
import sys
from pathlib import Path

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from zippto import analysis, ask, config as C, experiment, forecast, metrics  # noqa: E402

DAY, NIGHT = "#6366f1", "#f97316"
PERIOD_COLORS = {"Day": DAY, "Night": NIGHT}
GROUP_COLORS = {"control": "#6a4ce2", "free_delivery": "#00a888"}
GROUP_LABELS = {"control": "Control", "free_delivery": "Free delivery"}

st.set_page_config(page_title="Zippto Night Owl", layout="wide")
st.markdown("""<style>
.stApp {background: linear-gradient(180deg,#eef2ff 0%,#fdf4ff 45%,#fff7ed 100%);}
[data-testid="stSidebar"] {background: linear-gradient(180deg,#e0e7ff,#fae8ff);}
h1 {background: linear-gradient(90deg,#312e81,#7c3aed,#db2777,#ea580c); color:#fff !important;
    padding: 1.1rem 1.5rem !important; border-radius: 18px;}
[data-testid="stMetric"] {border-radius:16px; padding:14px 16px; box-shadow:0 6px 16px rgba(49,46,129,.18);}
[data-testid="stMetric"] * {color:#fff !important;}
[data-testid="stColumn"]:nth-of-type(6n+1) [data-testid="stMetric"] {background:#4f46e5;}
[data-testid="stColumn"]:nth-of-type(6n+2) [data-testid="stMetric"] {background:#7c3aed;}
[data-testid="stColumn"]:nth-of-type(6n+3) [data-testid="stMetric"] {background:#db2777;}
[data-testid="stColumn"]:nth-of-type(6n+4) [data-testid="stMetric"] {background:#c2410c;}
[data-testid="stColumn"]:nth-of-type(6n+5) [data-testid="stMetric"] {background:#0f766e;}
[data-testid="stColumn"]:nth-of-type(6n) [data-testid="stMetric"] {background:#1d4ed8;}
button[data-baseweb="tab"] {background:#fff; border-radius:999px; padding:0 14px;}
button[data-baseweb="tab"][aria-selected="true"] {background:#ede9fe;}
</style>""", unsafe_allow_html=True)


@st.cache_data(show_spinner="Preparing data (first run only)...")
def load():
    # Online hosting starts without data/raw (it is not in GitHub), so fetch it once.
    if not (Path(__file__).resolve().parents[1] / "data" / "raw" / "orders.csv").exists():
        sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
        import download_data
        download_data.main()
    needed = ["delivered_orders.parquet", "store_nights.parquet", "cleaning_log.csv"]
    if not all((C.PROCESSED_DIR / f).exists() for f in needed):
        analysis.cleaning.run()
    orders = pd.read_parquet(C.PROCESSED_DIR / needed[0])
    grid = pd.read_parquet(C.PROCESSED_DIR / needed[1])
    log = pd.read_csv(C.PROCESSED_DIR / needed[2])
    raw = analysis.cleaning.load_raw()
    return orders, grid, log, raw["experiment"].merge(raw["customers"], on="customer_id")


def rupees(v, d=0):
    return f"{'-' if v < 0 else ''}₹{abs(v):,.{d}f}"


def money_short(v):
    if abs(v) >= 1e7:
        return f"{'-' if v < 0 else ''}₹{abs(v) / 1e7:,.2f} Cr"
    if abs(v) >= 1e5:
        return f"{'-' if v < 0 else ''}₹{abs(v) / 1e5:,.2f} L"
    return rupees(v)


def show(fig, title, height=340, y_title=None):
    fig.update_layout(title=dict(text=title, font=dict(size=15)), height=height, margin=dict(l=10, r=10, t=50, b=10),
                      legend=dict(orientation="h", y=-0.18), yaxis_title=y_title, bargap=0.35, barcornerradius=4)
    st.plotly_chart(fig, width="stretch", config={"displayModeBar": False})


def bar(x, y, color, text_format="{:,.0f}", name=None):
    return go.Bar(x=x, y=y, marker_color=color, name=name, text=[text_format.format(v) for v in y],
                  textposition="outside", cliponaxis=False)


try:
    orders, grid, log, assigned = load()
except FileNotFoundError as error:
    st.error(str(error))
    st.stop()

# ---------------- filters ----------------
st.sidebar.header("Filters")
all_cities = sorted(orders["city"].unique())
cities = st.sidebar.multiselect("City", all_cities, default=all_cities)
bands = st.sidebar.multiselect("Hour band (IST)", C.HOUR_BANDS, default=C.HOUR_BANDS)
weeks = st.sidebar.slider("Week", 1, 16, (9, 16), help="Night delivery launched in week 9 (28 Sep 2026).")
groups = st.sidebar.multiselect("Experiment group", list(GROUP_LABELS), default=list(GROUP_LABELS),
                                format_func=GROUP_LABELS.get,
                                help="Customer's assigned group. In weeks 1-8 this is the group they joined later.")

selected_bands = orders["hour_band"].isin(bands)
data = orders[orders["city"].isin(cities) & selected_bands & orders["week"].between(*weeks)
              & orders["experiment_group"].isin(groups)]
# Empty store-nights have no hour or customer, so they are only charged when the whole night is in view
idle_grid = None
if "00-04" in bands and set(groups) == set(GROUP_LABELS):
    idle_grid = grid[grid["city"].isin(cities) & grid["week"].between(*weeks)]

st.title("Zippto Night Owl")
st.caption("Are late-night orders making or losing money? Cleaned, delivered orders. "
           "Night = 00:00 to before 04:00 IST.")

if data.empty:
    st.warning("No delivered orders match these filters. Widen the selection in the sidebar.")
    st.stop()

kpi = metrics.summary(data, idle_grid)
repeat, repeaters, night_customers = metrics.night_repeat_rate(data)
cols = st.columns(6)
cols[0].metric("Total orders", f"{kpi['orders']:,}", border=True)
cols[1].metric("GMV", money_short(kpi["gmv"]), help=f"{rupees(kpi['gmv'], 2)}. Net of refunds: "
               f"{rupees(kpi['net_gmv'], 2)}", border=True)
cols[2].metric("Average order value", rupees(kpi["aov"], 2), border=True)
cols[3].metric("CM per order", rupees(kpi["cm_per_order"], 2), help="Contribution margin per order, "
               "before refunds", border=True)
cols[4].metric("Night repeat rate", "n/a" if night_customers == 0 else f"{repeat:.2f}%",
               help=f"{repeaters:,} of {night_customers:,} night customers ordered twice or more within the selected filters", border=True)
cols[5].metric("On-time delivery", f"{kpi['on_time_pct']:.2f}%", border=True)

tabs = st.tabs(["Night vs day", "Cities", "Hour bands", "Weekly trends", "Experiment", "Drill-down",
                "Forecast", "Ask the data", "Data quality"])

# ---------------- night vs day ----------------
with tabs[0]:
    by = metrics.unit_economics(data, "period")
    left, mid, right = st.columns(3)
    for col, field, title, fmt in [(left, "contribution_per_order", "Contribution margin per order (₹)", "{:,.2f}"),
                                   (mid, "gmv_per_order", "Average order value (₹)", "{:,.0f}")]:
        with col:
            show(go.Figure(bar(by["period"], by[field], [PERIOD_COLORS[p] for p in by["period"]], fmt)), title)
    with right:
        on_time = data.groupby("period")["on_time"].mean() * 100
        show(go.Figure(bar(on_time.index, on_time.values, [PERIOD_COLORS[p] for p in on_time.index], "{:.1f}%")),
             "On-time delivery (%)")
    st.caption("Night orders are promised in 15 minutes and day orders in 10, so on-time % is not like for like.")
    st.subheader("Per-order build-up")
    lines = {"Orders": "orders", "GMV": "gmv_per_order", "Discount": "discount_per_order",
             "Delivery fee": "delivery_fee_per_order", "Net revenue": "net_revenue_per_order",
             "Rider cost": "rider_cost_per_order", "Packaging": "packaging_cost_per_order",
             "Night store cost": "night_store_cost_per_order", "Contribution margin": "contribution_per_order",
             "CM if refunds are deducted": "cm_after_refunds_per_order"}
    table = by.set_index("period")[list(lines.values())].T
    table.index = list(lines)
    as_text = table.astype(object).apply(lambda row: row.map(
        ("{:,.0f}" if row.name == "Orders" else "{:,.2f}").format), axis=1)
    st.dataframe(as_text, width="stretch")
    st.caption("Net revenue = 22% × (GMV − discount) + delivery fee. Contribution = net revenue − rider − "
               "packaging − night store cost.")

# ---------------- cities ----------------
with tabs[1]:
    by = metrics.unit_economics(data, ["city", "period"])
    left, right = st.columns(2)
    with left:
        fig = go.Figure([bar(p["city"], p["contribution_per_order"], PERIOD_COLORS[n], name=n)
                         for n, p in by.groupby("period")])
        show(fig, "Contribution margin per order (₹)")
    with right:
        net = data.groupby("city")[["gmv", "refund_amount"]].sum()
        net = (net["gmv"] - net["refund_amount"]).sort_values(ascending=False)
        show(go.Figure(bar(net.index, net.values / 1e5, DAY, "{:,.1f}")), "Net GMV by city (₹ lakh)")
    st.dataframe(by[["city", "period", "orders", "gmv", "refunds", "contribution", "contribution_per_order"]]
                 .style.format({c: "{:,.0f}" for c in ["orders", "gmv", "refunds", "contribution"]}
                               | {"contribution_per_order": "{:,.2f}"}), hide_index=True, width="stretch")

# ---------------- hour bands ----------------
with tabs[2]:
    by = metrics.unit_economics(data, "hour_band")
    labels = by["hour_band"].astype(str)
    colors = [NIGHT if b == "00-04" else DAY for b in labels]
    left, right = st.columns(2)
    with left:
        show(go.Figure(bar(labels, by["orders"], colors)), "Orders by hour band (IST)")
    with right:
        show(go.Figure(bar(labels, by["contribution_per_order"], colors, "{:,.1f}")),
             "Contribution margin per order (₹)")
    hourly = data.groupby("hour").size().reindex(range(24), fill_value=0)
    show(go.Figure(go.Bar(x=hourly.index, y=hourly.values,
                          marker_color=[NIGHT if h < 4 else DAY for h in hourly.index])), "Orders by hour of day", 280)

# ---------------- weekly ----------------
with tabs[3]:
    by = metrics.unit_economics(data, ["week", "period"])
    for field, title in [("orders", "Orders per week"), ("contribution_per_order", "CM per order by week (₹)"),
                         ("gmv_per_order", "Average order value by week (₹)")]:
        fig = go.Figure([go.Scatter(x=p["week"], y=p[field], name=n, mode="lines+markers",
                                    line=dict(color=PERIOD_COLORS[n], width=2), marker=dict(size=8))
                         for n, p in by.groupby("period")])
        fig.update_layout(hovermode="x unified", xaxis=dict(dtick=1, title="Week"))
        show(fig, title, 300)

# ---------------- experiment ----------------
with tabs[4]:
    st.markdown("Night orders cost ₹25 delivery in **control** and ₹0 with **free delivery**. "
                "Metrics are per assigned customer, including those who did not order.")
    exp_weeks = (max(weeks[0], 9), weeks[1])
    if weeks[1] < 9:
        st.info("The experiment started in week 9. Move the week filter to include weeks 9-16.")
    elif not groups:
        st.info("Pick at least one experiment group.")
    else:
        users = assigned[assigned["city"].isin(cities)].set_index("customer_id")
        base = orders[orders["city"].isin(cities) & selected_bands & orders["week"].between(*exp_weeks)]
        night = base[base["is_night"]]
        per_user = night.groupby("customer_id").agg(night_orders=("order_id", "size"), night_gmv=("gmv", "sum"))
        cm = night.assign(cm=night["contribution"] + night["night_store_cost"]).groupby("customer_id")["cm"].sum()
        users = users.join(per_user).join(cm.rename("night_cm")).fillna(
            {"night_orders": 0, "night_gmv": 0, "night_cm": 0}).reset_index()
        users["converted"] = (users["night_orders"] > 0).astype(int)
        if night.empty:
            st.info("No night orders in this selection. Include the 00-04 hour band.")
        else:
            rows = {}
            for g in groups:
                u = users[users["experiment_group"] == g]
                rows[GROUP_LABELS[g]] = {
                    "Assigned customers": len(u), "Night orders": int(u["night_orders"].sum()),
                    "Conversion %": 100 * u["converted"].mean(),
                    "Night orders per customer": u["night_orders"].mean(),
                    "Night AOV (₹)": u["night_gmv"].sum() / max(u["night_orders"].sum(), 1),
                    "CM per order before store cost (₹)": u["night_cm"].sum() / max(u["night_orders"].sum(), 1),
                    "CM per customer before store cost (₹)": u["night_cm"].mean()}
            decimals = {"Assigned customers": 0, "Night orders": 0, "Night orders per customer": 4}
            summary = pd.DataFrame(rows).astype(object).apply(
                lambda row: row.map(f"{{:,.{decimals.get(row.name, 2)}f}}".format), axis=1)
            st.dataframe(summary, width="stretch")
            left, right = st.columns(2)
            for col, key in [(left, "Night orders per customer"), (right, "CM per customer before store cost (₹)")]:
                with col:
                    show(go.Figure(bar(list(rows), [r[key] for r in rows.values()],
                                       [GROUP_COLORS[g] for g in groups], "{:,.3f}")), key)
            if len(groups) == 2:
                tests = {"Conversion (%)": experiment.compare_conversion(users),
                         "Night orders per customer": experiment.compare_means(users, "night_orders"),
                         "Night CM per customer (₹)": experiment.compare_means(users, "night_cm")}
                st.subheader("Free delivery compared with control")
                st.dataframe(pd.DataFrame(tests).T[["difference", "ci_low", "ci_high", "lift_pct", "p_value"]]
                             .rename(columns={"difference": "Difference", "ci_low": "95% CI low",
                                              "ci_high": "95% CI high", "lift_pct": "Lift %", "p_value": "p-value"})
                             .style.format("{:,.4f}"), width="stretch")
                st.caption("p below 0.05 is treated as significant. Slicing by city, band or week runs many "
                           "tests, so treat results for small slices as exploratory.")
                wk = []
                for w in range(exp_weeks[0], exp_weeks[1] + 1):
                    counts = night[night["week"] == w].groupby("customer_id").size()
                    u = users[["experiment_group"]].assign(n=users["customer_id"].map(counts).fillna(0))
                    wk.append({"week": w, **experiment.compare_means(u, "n")})
                wk = pd.DataFrame(wk)
                fig = go.Figure(go.Scatter(
                    x=wk["week"], y=wk["lift_pct"], mode="lines+markers", line=dict(color=NIGHT, width=2),
                    marker=dict(size=8), error_y=dict(type="data", symmetric=False,
                                                      array=wk["lift_ci_high"] - wk["lift_pct"],
                                                      arrayminus=wk["lift_pct"] - wk["lift_ci_low"])))
                fig.add_hline(y=0, line_color="#888888", line_width=1)
                fig.update_layout(xaxis=dict(dtick=1, title="Week"))
                show(fig, "Lift in night orders per customer by week (%), with 95% CI")
            else:
                st.info("Select both groups to see the statistical comparison.")

# ---------------- drill-down ----------------
with tabs[5]:
    st.markdown("Go from city to store to individual orders. Sidebar filters still apply.")
    city = st.selectbox("City to inspect", sorted(data["city"].unique()))
    part = data[data["city"] == city]
    stores = metrics.unit_economics(part, ["store_id", "period"])
    st.dataframe(stores[["store_id", "period", "orders", "contribution", "contribution_per_order"]]
                 .style.format({"orders": "{:,.0f}", "contribution": "{:,.0f}", "contribution_per_order": "{:,.2f}"}),
                 hide_index=True, width="stretch")
    store = st.selectbox("Store", sorted(part["store_id"].unique()))
    detail = part[part["store_id"] == store]
    dates = sorted(detail["order_date"].dt.date.unique())
    date = st.selectbox("Date", dates, index=len(dates) - 1)
    detail = detail[detail["order_date"].dt.date == date].sort_values("created_at_ist")
    columns = ["order_id", "created_at_ist", "period", "customer_id", "gmv", "discount", "delivery_fee",
               "net_revenue", "rider_cost", "packaging_cost", "night_store_cost", "contribution", "refund_amount"]
    st.dataframe(detail[columns], hide_index=True, width="stretch")
    st.download_button("Download these orders (CSV)", detail[columns].to_csv(index=False),
                       f"{store}_{date}.csv", "text/csv")

# ---------------- forecast ----------------
with tabs[6]:
    st.markdown("Four weeks of night orders after 22 November. Uses all eight night weeks and the city filter only.")
    if not cities:
        st.info("Pick at least one city.")
    else:
        series = sum(forecast.daily_night_orders(orders, c) for c in cities)
        future, scores, method = forecast.forecast(series)
        actual = series.groupby((series.index - C.DATA_START).days // 7 + 1).sum()
        fig = go.Figure([
            go.Scatter(x=actual.index, y=actual.values, name="Actual", mode="lines+markers",
                       line=dict(color=NIGHT, width=2), marker=dict(size=8)),
            go.Scatter(x=future["week"], y=future["forecast_orders"], name="Forecast", mode="lines+markers",
                       line=dict(color=NIGHT, width=2, dash="dash"),
                       error_y=dict(type="data", symmetric=False, array=future["high"] - future["forecast_orders"],
                                    arrayminus=future["forecast_orders"] - future["low"]))])
        fig.update_layout(xaxis=dict(title="Week"), yaxis=dict(rangemode="tozero"))
        show(fig, "Night orders per week")
        st.dataframe(future, hide_index=True, width="stretch")
        st.caption(f"Method: {method.lower()} (lowest daily error on a two-week hold-out). Assumes pricing and "
                   "stores stay as they are.")
        st.dataframe(scores.style.format({c: "{:.2f}" for c in scores.columns[1:]}), hide_index=True)

# ---------------- ask ----------------
with tabs[7]:
    st.markdown("Ask for one metric, optionally with a city, week, night or day, hour band or experiment group. "
                "This is a rule-based lookup over the full cleaned data (sidebar filters are not applied). "
                "It says so when it does not understand.")
    st.caption("Examples: " + " · ".join(ask.EXAMPLES))
    history = st.session_state.setdefault("chat", [])
    with st.form("ask", clear_on_submit=True):
        question = st.text_input("Your question")
        sent = st.form_submit_button("Ask")
    if sent and question.strip():
        history.append((question, ask.answer(question, orders)))
    for q, reply in reversed(history):
        with st.chat_message("user"):
            st.write(q)
        with st.chat_message("assistant"):
            if reply["ok"]:
                st.markdown(reply["text"])
            else:
                st.warning(reply["text"])

# ---------------- quality ----------------
with tabs[8]:
    st.markdown("Every cleaning step, with row counts, produced by the pipeline.")
    st.dataframe(log, hide_index=True, width="stretch")
