"""Analysis of the night free-delivery experiment.

Customers (not orders) were randomised, so every test uses one row per assigned
customer. Customers who never ordered stay in as zeros.
"""
import numpy as np
import pandas as pd
from scipy import stats

from . import config as C

T, K = "free_delivery", "control"
Z95 = stats.norm.ppf(0.975)


def user_table(delivered, experiment, customers):
    """One row per assigned customer with pre-launch and post-launch totals."""
    d = delivered.copy()
    d["contribution_before_store"] = d["contribution"] + d["night_store_cost"]
    users = experiment.merge(customers, on="customer_id").set_index("customer_id")

    def totals(mask, prefix):
        g = d[mask].groupby("customer_id")
        return g.agg(**{f"{prefix}_orders": ("order_id", "size"), f"{prefix}_gmv": ("gmv", "sum"),
                        f"{prefix}_cm": ("contribution_before_store", "sum"),
                        f"{prefix}_cm_loaded": ("contribution", "sum")})

    for frame in (totals(~d["since_launch"], "pre"),
                  totals(d["since_launch"] & d["is_night"], "night"),
                  totals(d["since_launch"] & ~d["is_night"], "day")):
        users = users.join(frame)
    weekly = (d[d["since_launch"] & d["is_night"]]
              .groupby(["customer_id", "week"]).size().unstack(fill_value=0)
              .add_prefix("night_wk"))
    users = users.join(weekly)
    num = [c for c in users.columns if c.startswith(("pre_", "night_", "day_"))]
    users[num] = users[num].fillna(0)
    users["converted"] = (users["night_orders"] > 0).astype(int)
    users["post_orders"] = users["night_orders"] + users["day_orders"]
    users["post_cm"] = users["night_cm"] + users["day_cm"]
    users["tenure_days"] = (C.LAUNCH - pd.to_datetime(users["signup_date"])).dt.days
    return users.reset_index()


def compare_means(users, column):
    """Difference in per-customer means: Welch t-test, 95% CI and relative lift."""
    a = users.loc[users["experiment_group"] == T, column].to_numpy(float)
    b = users.loc[users["experiment_group"] == K, column].to_numpy(float)
    va, vb = a.var(ddof=1) / len(a), b.var(ddof=1) / len(b)
    diff = a.mean() - b.mean()
    se = np.sqrt(va + vb)
    test = stats.ttest_ind(a, b, equal_var=False)
    half = stats.t.ppf(0.975, test.df) * se
    # CI for the ratio of means (delta method on the log ratio)
    lift = lift_low = lift_high = np.nan
    if a.mean() > 0 and b.mean() > 0:
        log_ratio = np.log(a.mean() / b.mean())
        log_se = np.sqrt(va / a.mean() ** 2 + vb / b.mean() ** 2)
        lift, lift_low, lift_high = (100 * (np.exp(log_ratio + k * log_se) - 1) for k in (0, -Z95, Z95))
    return {"free_delivery": a.mean(), "control": b.mean(), "difference": diff,
            "ci_low": diff - half, "ci_high": diff + half, "p_value": test.pvalue,
            "lift_pct": lift, "lift_ci_low": lift_low, "lift_ci_high": lift_high}


def compare_conversion(users):
    """Two-proportion z-test for the share of customers with at least one night order."""
    g = users.groupby("experiment_group")["converted"].agg(["sum", "size"])
    (xa, na), (xb, nb) = g.loc[T], g.loc[K]
    pa, pb = xa / na, xb / nb
    pooled = (xa + xb) / (na + nb)
    z = (pa - pb) / np.sqrt(pooled * (1 - pooled) * (1 / na + 1 / nb))
    se = np.sqrt(pa * (1 - pa) / na + pb * (1 - pb) / nb)
    log_se = np.sqrt((1 - pa) / xa + (1 - pb) / xb)
    ratio = np.log(pa / pb)
    return {"free_delivery": 100 * pa, "control": 100 * pb, "difference": 100 * (pa - pb),
            "ci_low": 100 * (pa - pb - Z95 * se), "ci_high": 100 * (pa - pb + Z95 * se),
            "p_value": 2 * stats.norm.sf(abs(z)), "lift_pct": 100 * (pa / pb - 1),
            "lift_ci_low": 100 * (np.exp(ratio - Z95 * log_se) - 1),
            "lift_ci_high": 100 * (np.exp(ratio + Z95 * log_se) - 1)}


def compare_ratio(users, num, den):
    """Per-order metrics (AOV, CM per order). Orders from one customer are correlated,
    so the standard error is computed at customer level (delta method)."""
    out, var = {}, {}
    for group in (T, K):
        u = users[users["experiment_group"] == group]
        y, x = u[num].to_numpy(float), u[den].to_numpy(float)
        ratio = y.sum() / x.sum()
        var[group] = (y - ratio * x).var(ddof=1) / (len(u) * x.mean() ** 2)
        out[group] = ratio
    diff = out[T] - out[K]
    se = np.sqrt(var[T] + var[K])
    lift = 100 * (out[T] / out[K] - 1) if out[K] > 0 else np.nan
    return {"free_delivery": out[T], "control": out[K], "difference": diff,
            "ci_low": diff - Z95 * se, "ci_high": diff + Z95 * se,
            "p_value": 2 * stats.norm.sf(abs(diff / se)), "lift_pct": lift,
            "lift_ci_low": np.nan, "lift_ci_high": np.nan}


def results_table(users):
    rows = {
        "Night conversion (% of customers)": compare_conversion(users),
        "Night orders per assigned customer": compare_means(users, "night_orders"),
        "Night AOV (Rs)": compare_ratio(users, "night_gmv", "night_orders"),
        "Night CM per order, before store cost (Rs)": compare_ratio(users, "night_cm", "night_orders"),
        "Night CM per order, fully loaded (Rs)": compare_ratio(users, "night_cm_loaded", "night_orders"),
        "Night CM per customer, before store cost (Rs)": compare_means(users, "night_cm"),
        "Day orders per customer": compare_means(users, "day_orders"),
        "All orders per customer since launch": compare_means(users, "post_orders"),
        "All CM per customer, before store cost (Rs)": compare_means(users, "post_cm"),
    }
    return pd.DataFrame(rows).T.rename_axis("metric").reset_index()


def balance_table(users):
    """Were the two groups alike before the experiment started?"""
    rows = []
    for label, column in [("Orders per customer, weeks 1-8", "pre_orders"),
                          ("GMV per customer, weeks 1-8 (Rs)", "pre_gmv"),
                          ("Days since signup at launch", "tenure_days")]:
        r = compare_means(users, column)
        pooled_sd = users[column].std()
        rows.append({"check": label, "free_delivery": r["free_delivery"], "control": r["control"],
                     "std_mean_diff": r["difference"] / pooled_sd, "p_value": r["p_value"]})
    share = pd.crosstab(users["city"], users["experiment_group"])
    city_p = stats.chi2_contingency(share).pvalue
    for city in share.index:
        a, b = share.loc[city, T] / share[T].sum(), share.loc[city, K] / share[K].sum()
        rows.append({"check": f"% of customers in {city}", "free_delivery": 100 * a, "control": 100 * b,
                     "std_mean_diff": (a - b) / np.sqrt((a * (1 - a) + b * (1 - b)) / 2), "p_value": city_p})
    sizes = users["experiment_group"].value_counts()
    srm = stats.chisquare([sizes[T], sizes[K]])
    rows.append({"check": "Group size (sample ratio vs 50:50)", "free_delivery": sizes[T],
                 "control": sizes[K], "std_mean_diff": np.nan, "p_value": srm.pvalue})
    return pd.DataFrame(rows)


def weekly_effect(users):
    """Lift in night orders per customer, week by week."""
    rows = []
    for column in sorted((c for c in users.columns if c.startswith("night_wk")),
                         key=lambda c: int(c[8:])):
        r = compare_means(users, column)
        rows.append({"week": int(column[8:]), **r})
    return pd.DataFrame(rows)


def novelty_test(users):
    """Does the effect shrink? Compare each customer's change from weeks 9-12 to weeks 13-16."""
    u = users.copy()
    u["early"] = u[[f"night_wk{w}" for w in range(9, 13)]].sum(axis=1)
    u["late"] = u[[f"night_wk{w}" for w in range(13, 17)]].sum(axis=1)
    u["change"] = u["late"] - u["early"]
    return {"early": compare_means(u, "early"), "late": compare_means(u, "late"),
            "change": compare_means(u, "change")}


def adjusted_effect(users, column="night_orders"):
    """Robustness check: regression estimate controlling for pre-launch behaviour, tenure and city."""
    X = pd.concat([
        pd.Series(1.0, index=users.index, name="const"),
        (users["experiment_group"] == T).astype(float).rename("treatment"),
        users[["pre_orders", "tenure_days"]].astype(float),
        pd.get_dummies(users["city"], drop_first=True).astype(float),
    ], axis=1).to_numpy()
    y = users[column].to_numpy(float)
    beta = np.linalg.lstsq(X, y, rcond=None)[0]
    resid = y - X @ beta
    bread = np.linalg.inv(X.T @ X)
    cov = bread @ (X.T @ (X * resid[:, None] ** 2)) @ bread    # heteroskedasticity-robust (HC0)
    se = np.sqrt(cov[1, 1])
    return {"difference": beta[1], "ci_low": beta[1] - Z95 * se, "ci_high": beta[1] + Z95 * se,
            "p_value": 2 * stats.norm.sf(abs(beta[1] / se))}
