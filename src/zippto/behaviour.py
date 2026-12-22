"""Do customers who order at night also order more during the day?"""
import pandas as pd
from scipy import stats


def night_user_day_orders(users):
    """Compare night users with everyone else, before and after launch (8 weeks each).

    Night users choose themselves, so the change from the pre-launch period is the
    fairer comparison. The randomised experiment gives a second, causal check.
    """
    rows = []
    for label, column in [("Day orders, weeks 1-8 (pre-launch)", "pre_orders"),
                          ("Day orders, weeks 9-16", "day_orders"),
                          ("Change in day orders", "change")]:
        values = users["day_orders"] - users["pre_orders"] if column == "change" else users[column]
        a, b = values[users["converted"] == 1], values[users["converted"] == 0]
        test = stats.ttest_ind(a, b, equal_var=False)
        ci = test.confidence_interval()
        rows.append({"measure": label, "night_users": a.mean(), "other_users": b.mean(),
                     "difference": a.mean() - b.mean(), "ci_low": ci.low, "ci_high": ci.high,
                     "p_value": test.pvalue, "night_user_count": len(a), "other_user_count": len(b)})
    return pd.DataFrame(rows)
