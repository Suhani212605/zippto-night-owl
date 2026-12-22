"""Zippto Night Owl dashboard.   Run from the project root:  streamlit run dashboard/app.py"""
import re
import sys
from pathlib import Path

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from zippto import analysis, ask, config as C, experiment, forecast, metrics  # noqa: E402

DAY, NIGHT = BLUE, PURPLE
PERIOD_COLORS = {"Day": DAY, "Night": NIGHT}
GROUP_COLORS = {"control": "#6a4ce2", "free_delivery": "#00a888"}
GROUP_LABELS = {"control": "Control", "free_delivery": "Free delivery"}

st.set_page_config(page_title="Zippto Night Owl", layout="wide")
DARK = st.session_state.get("dark", False)
BG, CARD, SIDE, INK, MUTED, LINE = (("#0e1013", "#191c22", "#1f232b", "#f3f5f8", "#99a2b3", "#2a2f39") if DARK
                                    else ("#f4f5fb", "#ffffff", "#f1f2f9", "#1b2140", "#69718c", "#e6e8f2"))
BLUE, PURPLE, TEAL = ("#2dd4bf", "#3b82f6", "#22d3ee") if DARK else ("#6a55e0", "#22aeb4", "#f0a04b")
GOOD, BAD = ("#4ade80", "#f87171") if DARK else ("#15803d", "#b91c1c")
st.markdown(f"""<style>
.stApp, [data-testid="stHeader"] {{background:{BG}; color:{INK};}}
[data-testid="stSidebar"] {{background:{SIDE};}}
.stApp :is(h1,h2,h3,p,label,li,summary), [data-testid="stHeader"] * {{color:{INK};}}
[data-testid="stCaptionContainer"] p {{color:{MUTED};}}
.stApp [data-baseweb="select"] > div, .stApp [data-baseweb="input"], .stApp input, .stApp button[kind^="secondary"],
[data-baseweb="popover"] :is(ul,li), [data-testid="stForm"] {{background:{CARD} !important; color:{INK} !important; border-color:{LINE} !important;}}
.stApp [data-baseweb="tag"] {{background:#4f46e5;}} .stApp [data-baseweb="tag"] * {{color:#fff;}}
.hero h1 {{font-size:1.9rem; margin:0; padding:0;}} .hero p {{color:{MUTED}; margin:.2rem 0 0;}}
.kpis {{display:grid; grid-template-columns:repeat(auto-fit,minmax(190px,1fr)); gap:12px; margin:8px 0 14px;}}
.kpi {{background:{CARD}; border:1px solid {LINE}; border-top:3px solid #6366f1; border-radius:14px; padding:14px 16px; box-shadow:0 3px 10px rgba(15,23,42,.08);}}
.kpi span {{display:block; color:{MUTED}; font-size:.85rem;}}
.kpi b {{display:block; font-size:clamp(1.3rem,2vw,1.8rem); white-space:normal; overflow-wrap:anywhere;}}
.stApp [data-baseweb="tab-list"] {{flex-wrap:wrap;}}
.stApp button[data-baseweb="tab"][aria-selected="true"] {{background:rgba(99,102,241,.18); border-radius:8px; padding:0 10px;}}
.tbl {{overflow:auto; max-height:430px; border:1px solid {LINE}; border-radius:10px; background:{CARD}; margin-bottom:6px;}}
.tbl table {{width:100%; border-collapse:collapse; font-size:.85rem; color:{INK};}}
.tbl :is(th,td) {{padding:7px 10px; border-bottom:1px solid {LINE}; white-space:nowrap; text-align:right;}}
.tbl th {{background:{SIDE};}}
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&display=swap');
.stApp, .stApp :is(h1,h2,h3,p,label,input,button,table) {{font-family:'Inter',system-ui,sans-serif;}}
.block-container {{max-width:1500px; padding:3.5rem 2rem 2rem;}}
[data-testid="stSidebar"] {{border-right:1px solid {LINE};}}
[data-testid="stSidebar"] :is([data-testid="stMultiSelect"],[data-testid="stSlider"]) {{background:{CARD}; border:1px solid {LINE}; border-radius:14px; padding:12px 14px;}}
.stApp button[kind^="secondary"] {{border-radius:10px; font-weight:600;}}
.stApp button[kind^="secondary"]:hover {{border-color:{BLUE} !important; color:{BLUE} !important;}}
.hero {{display:flex; gap:14px; align-items:center; background:{CARD}; border:1px solid {LINE}; border-radius:16px; padding:14px 20px;}}
.logo {{font-size:1.6rem; padding:8px 11px; border-radius:12px; background:linear-gradient(135deg,{BLUE},{PURPLE});}}
.hero h1 {{font-size:1.5rem; font-weight:700;}} .hero small {{color:{MUTED};}}
.kpis {{grid-template-columns:repeat(3,minmax(0,1fr)); gap:16px;}}
@media (max-width:900px) {{.kpis {{grid-template-columns:repeat(2,minmax(0,1fr));}}}}
@media (max-width:600px) {{.kpis {{grid-template-columns:1fr;}}}}
.kpi {{border-top:1px solid {LINE}; border-left:4px solid var(--a,{BLUE}); border-radius:16px; padding:16px 18px; box-shadow:0 6px 20px rgba(20,30,70,.07);}}
.kpi i {{float:right; font-style:normal; font-size:1.15rem; padding:6px 9px; border-radius:10px; background:color-mix(in srgb,var(--a,{BLUE}) 14%,transparent);}}
.kpi b {{margin:4px 0;}} .kpi small {{color:{MUTED};}}
.stApp [data-baseweb="tab-list"] {{gap:4px; background:{CARD}; border:1px solid {LINE}; border-radius:14px; padding:6px;}}
.stApp button[data-baseweb="tab"] {{height:36px; border-radius:10px; padding:0 12px;}}
.stApp button[data-baseweb="tab"][aria-selected="true"] {{background:{BLUE}; padding:0 12px;}}
.stApp button[data-baseweb="tab"][aria-selected="true"] p {{color:{BG}; font-weight:600;}}
[data-baseweb="tab-highlight"], [data-baseweb="tab-border"] {{display:none;}}
[data-testid="stPlotlyChart"] {{background:{CARD}; border:1px solid {LINE}; border-radius:16px; overflow:hidden; box-shadow:0 6px 20px rgba(20,30,70,.06);}}
.tbl {{border-radius:14px;}} .tbl th {{color:{MUTED}; font-weight:600;}} .tbl tbody tr:hover {{background:{SIDE};}}
.block-container {{max-width:none; padding:3.2rem 2.2rem 2rem;}}
[data-testid="stSidebar"] {{background:{"#14161b" if DARK else "#1d2440"}; min-width:300px; border:0;}}
[data-testid="stSidebar"] :is(h2,p,label,span,[data-testid="stWidgetLabel"] *) {{color:#e8ebf7;}}
[data-testid="stSidebar"] :is([data-testid="stMultiSelect"],[data-testid="stSlider"]) {{background:rgba(255,255,255,.05); border-color:rgba(255,255,255,.10); padding:10px;}}
[data-testid="stSidebar"] [data-baseweb="select"] > div {{background:rgba(255,255,255,.07) !important; border-color:transparent !important;}}
[data-testid="stSidebar"] [data-baseweb="tag"] {{max-width:100%; background:{"#0f766e" if DARK else "#6a55e0"};}}
[data-testid="stSidebar"] [data-baseweb="tag"] span {{max-width:none; color:#fff;}}
[data-testid="stSidebar"] button[kind^="secondary"] {{background:rgba(255,255,255,.08) !important; border-color:rgba(255,255,255,.15) !important;}}
.kpis {{gap:18px;}} .kpi {{border:1px solid {LINE}; position:relative;}}
.kpi i {{float:left; margin-right:10px; padding:3px 7px; font-size:1rem;}}
.kpi b {{clear:both; padding-top:8px; font-size:clamp(1.5rem,2.2vw,2rem);}}
.kpi svg {{position:absolute; right:16px; bottom:40px; width:34%; height:38px;}}
.badge {{display:inline-block; font-size:.75rem; font-weight:600; border-radius:6px; padding:2px 7px; margin-right:6px;}}
.verdict {{background:{CARD}; border:1px solid {LINE}; border-left:5px solid var(--v); border-radius:14px; padding:14px 18px; margin:4px 0 14px;}}
</style>""", unsafe_allow_html=True)


def indian(v, d=0):
    whole, _, frac = f"{abs(v):.{d}f}".partition(".")
    if len(whole) > 3:
        whole = re.sub(r"(\d)(?=(\d\d)+$)", r"\1,", whole[:-3]) + "," + whole[-3:]
    return ("-" if v < 0 else "") + whole + (f".{frac}" if frac else "")


def html_table(obj, hide_index=False, width=None):
    styled = hasattr(obj, "to_html") and hasattr(obj, "data")
    frame = obj.data if styled else obj
    if styled:
        html = (obj.hide(axis="index") if hide_index else obj).to_html()
    else:
        html = frame.to_html(index=not hide_index, border=0)
    st.markdown('<div class="tbl">' + "".join(line.strip() for line in html.splitlines()) + "</div>",
                unsafe_allow_html=True)
    html_table.count += 1
    st.download_button("Download table (CSV)", frame.to_csv(index=not hide_index),
                       f"table_{html_table.count}.csv", "text/csv", key=f"table_{html_table.count}")


html_table.count = 0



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
    fig.update_layout(paper_bgcolor=CARD, plot_bgcolor=CARD, font=dict(color=INK), title_font_color=INK,
                      legend_font_color=INK, hoverlabel=dict(bgcolor=SIDE, font_color=INK))
    fig.update_xaxes(gridcolor=LINE, linecolor=LINE, automargin=True)
    fig.update_yaxes(gridcolor=LINE, zerolinecolor=MUTED, automargin=True)
    st.plotly_chart(fig, width="stretch", theme=None, config={"displayModeBar": False})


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
st.sidebar.button("Reset filters", on_click=lambda: [st.session_state.pop(k, None) for k in ("f_city", "f_band", "f_week", "f_group")])
all_cities = sorted(orders["city"].unique())
cities = st.sidebar.multiselect("City", all_cities, default=all_cities, key="f_city")
bands = st.sidebar.multiselect("Hour band (IST)", C.HOUR_BANDS, default=C.HOUR_BANDS, key="f_band")
weeks = st.sidebar.slider("Week", 1, 16, (9, 16), key="f_week", help="Night delivery launched in week 9 (28 Sep 2026).")
groups = st.sidebar.multiselect("Experiment group", list(GROUP_LABELS), default=list(GROUP_LABELS),
                                format_func=GROUP_LABELS.get, key="f_group",
                                help="Customer's assigned group. In weeks 1-8 this is the group they joined later.")

selected_bands = orders["hour_band"].isin(bands)
data = orders[orders["city"].isin(cities) & selected_bands & orders["week"].between(*weeks)
              & orders["experiment_group"].isin(groups)]
# Empty store-nights have no hour or customer, so they are only charged when the whole night is in view
idle_grid = None
if "00-04" in bands and set(groups) == set(GROUP_LABELS):
    idle_grid = grid[grid["city"].isin(cities) & grid["week"].between(*weeks)]

left, right = st.columns([5, 1], vertical_alignment="center")
period = orders.loc[orders["week"].between(*weeks), "order_date"]
left.markdown('<div class="hero"><div class="logo">🦉</div><div><h1>Zippto Night Owl</h1>'
              '<small>Are late-night orders making or losing money? &nbsp;•&nbsp; '
              f'{period.min():%d %b} to {period.max():%d %b %Y}, weeks {weeks[0]}-{weeks[1]} (IST)</small></div></div>',
              unsafe_allow_html=True)
right.toggle("🌙 Dark mode", key="dark")
if data.empty:
    st.warning("No delivered orders match these filters. Widen the selection in the sidebar.")
    st.stop()

kpi = metrics.summary(data, idle_grid)
repeat, repeaters, night_customers = metrics.night_repeat_rate(data)
cm = kpi["cm_per_order"]
cards = [
    ("Delivered orders", indian(kpi["orders"]), "Delivered orders matching the filters", INK),
    ("Net GMV", "₹" + indian(kpi["net_gmv"]), "GMV minus refunds. Gross GMV: ₹" + indian(kpi["gmv"]), INK),
    ("Average order value", "₹" + indian(kpi["aov"], 2), "Gross GMV per order", INK),
    ("Contribution margin / order", ("-" if cm < 0 else "") + "₹" + indian(abs(cm), 2),
     "Before refunds. Green is profit, red is loss", BAD if cm < 0 else GOOD),
    ("Night repeat rate", "n/a" if night_customers == 0 else f"{repeat:.2f}%",
     f"{repeaters:,} of {night_customers:,} night customers ordered twice or more", INK),
    ("On-time delivery", f"{kpi['on_time_pct']:.2f}%", "Delivered within the promised minutes", INK)]
extras = [("📦", BLUE, "Orders in this selection"), ("💰", PURPLE, "After refunds"),
          ("🧾", TEAL, "Before discounts"), ("⚖️", BAD if cm < 0 else GOOD, "Before refunds"),
          ("🔁", PURPLE, "Night customers with 2+ orders"), ("⏱️", TEAL, "Within promised time")]
shown = sorted(data["week"].unique())
weekly = [metrics.summary(data[data["week"] == w], None if idle_grid is None else idle_grid[idle_grid["week"] == w])
          for w in shown]


def trend(key, accent):
    """Mini line chart and change from the previous week, both from the filtered data."""
    values = [w[key] for w in weekly] if key else []
    if len(values) < 2:
        return "", ""
    low, span = min(values), (max(values) - min(values)) or 1
    points = " ".join(f"{100 * i / (len(values) - 1):.1f},{34 - 30 * (v - low) / span:.1f}" for i, v in enumerate(values))
    change = values[-1] - values[-2]
    if key == "on_time_pct":
        text = f"{change:+.2f} pp"
    else:
        text = f"{100 * change / abs(values[-2]):+.1f}%" if values[-2] else "n/a"
    color = GOOD if change >= 0 else BAD
    return (f'<svg viewBox="0 0 100 36" preserveAspectRatio="none"><polyline points="{points}" fill="none" '
            f'stroke="{accent}" stroke-width="2" vector-effect="non-scaling-stroke"/></svg>',
            f'<span class="badge" style="color:{color};background:color-mix(in srgb,{color} 14%,transparent)">{text}</span>')


html = ""
for (name, value, tip, color), (icon, accent, note), key in zip(
        cards, extras, ["orders", "net_gmv", "aov", "cm_per_order", None, "on_time_pct"]):
    line, badge = trend(key, accent)
    html += (f'<div class="kpi" style="--a:{accent}" title="{tip}"><i>{icon}</i><span>{name}</span>'
             f'<b style="color:{color}">{value}</b>{badge}<small>{"vs previous week" if badge else note}</small>{line}</div>')
st.markdown(f'<div class="kpis">{html}</div>', unsafe_allow_html=True)

# ---------------- overview ----------------
split = metrics.unit_economics(data, "period").set_index("period")
if "Night" in split.index:
    night_cm = split.loc["Night", "contribution_per_order"]
    total = split.loc["Night", "contribution"]
    word, tone = ("losing", BAD) if night_cm < 0 else ("making", GOOD)
    st.markdown(f'<div class="verdict" style="--v:{tone}"><b>Night delivery is {word} money</b> in this selection: '
                f'₹{indian(night_cm, 2)} per order, ₹{indian(total)} in total (before refunds).</div>',
                unsafe_allow_html=True)
left, right = st.columns([2.2, 1])
with left:
    by_week = metrics.unit_economics(data, ["week", "period"])
    fig = go.Figure([go.Scatter(x=p["week"], y=p["contribution_per_order"], name=n, mode="lines+markers",
                                fill="tozeroy", line=dict(color=PERIOD_COLORS[n], width=3, shape="spline", smoothing=0.5))
                     for n, p in by_week.groupby("period")])
    fig.update_layout(hovermode="x unified", xaxis=dict(dtick=1, title="Week"))
    show(fig, "Profit trend: contribution margin per order (₹)", 360)
with right:
    fig = go.Figure(go.Pie(labels=split.index, values=split["orders"], hole=0.7, sort=False, textinfo="percent",
                           marker=dict(colors=[PERIOD_COLORS[n] for n in split.index], line=dict(color=CARD, width=3))))
    fig.add_annotation(text=f"<b>{indian(kpi['orders'])}</b><br>orders", showarrow=False, font=dict(size=17))
    show(fig, "Day and night order mix", 360)
st.subheader("Detailed analysis")
st.sidebar.download_button("Download filtered orders (CSV)", lambda: data.to_csv(index=False),
                           "filtered_orders.csv", "text/csv")
tabs = st.tabs(["🌙 Night vs day", "🏙️ Cities", "🕐 Hour bands", "📈 Weekly trends", "🧪 Experiment", "🔍 Drill-down",
                "🔮 Forecast", "💬 Ask the data", "✅ Data quality"])

# ---------------- night vs day ----------------
with tabs[0]:
    by = metrics.unit_economics(data, "period")
    left, mid, right = st.columns(3)
    for col, field, title, fmt in [(left, "contribution_per_order", "Contribution margin per order (₹)", "{:,.2f}"),
                                   (mid, "gmv_per_order", "Average order value (₹)", "{:,.0f}")]:
        with col:
            show(go.Figure(bar(by["period"], by[field], [(GOOD if v >= 0 else BAD) if field == "contribution_per_order" else PERIOD_COLORS[p]
                                                  for p, v in zip(by["period"], by[field])], fmt)), title)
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
    html_table(as_text, width="stretch")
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
    html_table(by[["city", "period", "orders", "gmv", "refunds", "contribution", "contribution_per_order"]]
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
        show(go.Figure(bar(labels, by["contribution_per_order"], [GOOD if v >= 0 else BAD for v in by["contribution_per_order"]], "{:,.1f}")),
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
            html_table(summary, width="stretch")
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
                html_table(pd.DataFrame(tests).T[["difference", "ci_low", "ci_high", "lift_pct", "p_value"]]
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
    html_table(stores[["store_id", "period", "orders", "contribution", "contribution_per_order"]]
                 .style.format({"orders": "{:,.0f}", "contribution": "{:,.0f}", "contribution_per_order": "{:,.2f}"}),
                 hide_index=True, width="stretch")
    store = st.selectbox("Store", sorted(part["store_id"].unique()))
    detail = part[part["store_id"] == store]
    dates = sorted(detail["order_date"].dt.date.unique())
    date = st.selectbox("Date", dates, index=len(dates) - 1)
    detail = detail[detail["order_date"].dt.date == date].sort_values("created_at_ist")
    columns = ["order_id", "created_at_ist", "period", "customer_id", "gmv", "discount", "delivery_fee",
               "net_revenue", "rider_cost", "packaging_cost", "night_store_cost", "contribution", "refund_amount"]
    html_table(detail[columns], hide_index=True, width="stretch")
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
        html_table(future, hide_index=True, width="stretch")
        st.caption(f"Method: {method.lower()} (lowest daily error on a two-week hold-out). Assumes pricing and "
                   "stores stay as they are.")
        html_table(scores.style.format({c: "{:.2f}" for c in scores.columns[1:]}), hide_index=True)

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
    hit = log.set_index("issue")["rows_affected"]
    quality = [("Duplicate rows removed", "Duplicate order rows"), ("UTC timestamps converted", "Mixed UTC and IST timestamps"),
               ("City values standardised", "Inconsistent city spellings"), ("Test orders removed", "Test orders"),
               ("Refund rows moved", "Refunds stored as negative rows")]
    st.markdown('<div class="kpis">' + "".join(
        f'<div class="kpi" style="--a:{TEAL}"><span>{label}</span><b>{indian(hit[key])}</b><small>rows</small></div>'
        for label, key in quality if key in hit) + "</div>", unsafe_allow_html=True)
    fig = go.Figure(go.Bar(y=log["issue"], x=log["rows_affected"], orientation="h", marker_color=TEAL,
                           text=[indian(v) for v in log["rows_affected"]], textposition="outside", cliponaxis=False))
    fig.update_layout(yaxis=dict(autorange="reversed"), xaxis=dict(range=[0, log["rows_affected"].max() * 1.18]))
    show(fig, "Rows affected by each issue", 360)
    st.subheader("Cleaning process, before and after")
    html_table(log[["step", "issue", "rows_before", "rows_affected", "rows_after"]], hide_index=True)
    with st.expander("How each issue was found and fixed"):
        html_table(log[["issue", "how_identified", "method"]], hide_index=True)
