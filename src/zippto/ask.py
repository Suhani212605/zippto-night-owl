"""Ask the Data: a small rule-based question interpreter over the cleaned orders.

It runs offline with no language model. Every word in a question has to be
understood; if one is not, it says so and does not guess.
"""
import re

import pandas as pd

from . import config as C
from . import metrics

METRICS = [  # (pattern, key, label, format)
    (r"refund rate", "refund_rate_pct", "Refund rate", "{:.2f}%"),
    (r"on[- ]time( delivery)?( percentage| rate| %| pct)?", "on_time_pct", "On-time delivery", "{:.2f}%"),
    (r"average order value|aov", "aov", "Average order value", "Rs {:,.2f}"),
    (r"contribution margin per order|contribution per order|cm per order|margin per order", "cm_per_order",
     "Contribution margin per order", "Rs {:,.2f}"),
    (r"total contribution( margin)?|contribution( margin)?|cm|profit|loss", "contribution",
     "Total contribution", "Rs {:,.0f}"),
    (r"net gmv", "net_gmv", "Net GMV", "Rs {:,.0f}"),
    (r"refunds|refunded amount", "refunds", "Refunded amount", "Rs {:,.0f}"),
    (r"gmv|sales", "gmv", "GMV", "Rs {:,.0f}"),
    # "orders" is checked last and only if nothing else matched, because people also
    # say "for night orders" when they are asking about another metric
    (r"(number of |total |how many )?(delivered )?orders|order count", "orders", "Delivered orders", "{:,.0f}"),
]
BREAKDOWNS = {
    "city": r"(by|per|each) city|which city|city[- ]wise|compare cities",
    "week": r"(by|per|each) week|weekly( trend)?",
    "hour_band": r"(by|per|each) hour( band)?|hourly",
    "period": r"night (vs|versus|and|or) day|day (vs|versus|and|or) night",
    "experiment_group": r"(by|per|each) (experiment )?group|free delivery (vs|versus|and) control|"
                        r"control (vs|versus|and) free delivery",
}
STOPWORDS = set("a an and are at all be can did do does during for from give has have how i in is it me much "
                "of on orders order overall please show tell the there to was we were what whats with total "
                "delivered value percentage rate number night day nights days group users customers".split())

EXAMPLES = [
    "What is the average order value at night since launch?",
    "Contribution margin per order by city for night orders",
    "Night repeat rate in Hyderabad",
    "On-time percentage night vs day since launch",
    "Weekly orders at night",
    "Net GMV by city since launch",
]


def _take(pattern, text):
    """Find a whole-word pattern; return the match and the text with it removed."""
    match = re.search(rf"(?<![\w-])(?:{pattern})(?![\w-])", text)
    if not match:
        return None, text
    # collapse the gap, otherwise "margin per night order" would no longer match "margin per order"
    return match, " " + " ".join((text[:match.start()] + " " + text[match.end():]).split()) + " "


def parse(question):
    text = " " + re.sub(r"[?,.!']", " ", question.lower()) + " "
    filters, breakdown = {}, None

    for key, pattern in BREAKDOWNS.items():
        match, text = _take(pattern, text)
        if match:
            if breakdown:
                return {"error": "I can break a metric down one way at a time."}
            breakdown = key

    match, text = _take(r"since (the )?launch|post[- ]launch|after (the )?launch", text)
    if match:
        filters["weeks"] = (9, 16)
    match, text = _take(r"(before|pre)[- ](the )?launch", text)
    if match:
        filters["weeks"] = (1, 8)
    match, text = _take(r"(?:in |for )?weeks? (\d+)(?: ?(?:-|to|and) ?(\d+))?", text)
    if match:
        first, last = int(match.group(1)), int(match.group(2) or match.group(1))
        if not 1 <= first <= last <= 16:
            return {"error": "Weeks run from 1 to 16."}
        filters["weeks"] = (first, last)

    match, text = _take(r"(\d\d)(?::00)? ?(?:-|to) ?(\d\d)(?::00)?", text)
    if match:
        band = f"{match.group(1)}-{match.group(2)}"
        if band not in C.HOUR_BANDS:
            return {"error": f"Hour bands are {', '.join(C.HOUR_BANDS)}."}
        filters["hour_band"] = band

    cities = []
    for alias, city in C.CITY_NAMES.items():
        match, text = _take(alias, text)
        if match:
            cities.append(city)
    if cities:
        filters["cities"] = sorted(set(cities))

    for group, pattern in [("free_delivery", r"free[- ]delivery( group)?|treatment( group)?"),
                           ("control", r"control( group)?")]:
        match, text = _take(pattern, text)
        if match:
            filters["group"] = group

    # "night repeat rate" is taken before the night/day words are read
    repeat, text = _take(r"(night )?repeat rate", text)

    night, text = _take(r"(late[- ])?night(s|time)?|midnight", text)
    day, text = _take(r"day(s|time)?", text)
    if night and not day:
        filters["period"] = "Night"
    elif day and not night:
        filters["period"] = "Day"
    elif night and day:
        breakdown = breakdown or "period"
    text = re.sub(r"(?<![\w-])(late[- ])?(night(s|time)?|midnight|daytime)(?![\w-])", " ", text)
    text = " " + " ".join(text.split()) + " "

    metric = ("repeat", "Night repeat rate", "{:.2f}%") if repeat else None
    for pattern, key, label, fmt in METRICS:
        if key == "orders" and metric:
            continue
        match, text = _take(pattern, text)
        if match:
            if metric:
                return {"error": "Please ask about one metric at a time."}
            metric = (key, label, fmt)

    unknown = [w for w in text.split() if w not in STOPWORDS]
    if unknown:
        return {"error": f"I don't understand: {', '.join(unknown)}. I won't guess, so please rephrase."}
    if not metric:
        return {"error": "Name a metric: orders, GMV, net GMV, AOV, contribution, margin per order, "
                         "on-time %, refund rate, refunds or night repeat rate."}
    return {"metric": metric, "filters": filters, "breakdown": breakdown}


def _value(df, key, grid=None):
    if key == "repeat":
        return metrics.night_repeat_rate(df)[0]
    return metrics.summary(df, grid).get(key, float("nan"))


def answer(question, delivered):
    query = parse(question)
    if "error" in query:
        return {"ok": False, "text": query["error"]}
    key, label, fmt = query["metric"]
    f, breakdown = query["filters"], query["breakdown"]
    df, scope = delivered, []
    weeks = f.get("weeks")
    if key == "repeat":
        weeks = weeks or (9, 16)
    if weeks:
        df = df[df["week"].between(*weeks)]
        scope.append(f"week {weeks[0]}" if weeks[0] == weeks[1] else f"weeks {weeks[0]}-{weeks[1]}")
    else:
        scope.append("all 16 weeks")
    if "cities" in f:
        df = df[df["city"].isin(f["cities"])]
        scope.append(" + ".join(f["cities"]))
    if "period" in f and key != "repeat":
        df = df[df["period"] == f["period"]]
        scope.append(f"{f['period'].lower()} orders")
    if "hour_band" in f:
        df = df[df["hour_band"] == f["hour_band"]]
        scope.append(f"{f['hour_band']} IST")
    if "group" in f:
        df = df[df["experiment_group"] == f["group"]]
        scope.append(f"{f['group']} group")
    if df.empty:
        return {"ok": False, "text": f"There are no delivered orders for {', '.join(scope)}."}

    title = f"{label} ({', '.join(scope)})"
    if not breakdown:
        value = _value(df, key)
        if pd.isna(value):
            return {"ok": False, "text": f"{label} is undefined for this selection (no night orders)."}
        return {"ok": True, "text": f"{title}: {fmt.format(value)}", "value": value, "table": None}
    rows = [{breakdown: name, label: _value(part, key)}
            for name, part in df.groupby(breakdown, observed=True)]
    table = pd.DataFrame(rows)
    text = title + "\n\n" + "\n".join(
        f"- {r[breakdown]}: {fmt.format(r[label]) if pd.notna(r[label]) else 'n/a'}" for r in rows)
    return {"ok": True, "text": text, "table": table, "value": None}
