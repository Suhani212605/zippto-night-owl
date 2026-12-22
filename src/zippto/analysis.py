"""Run cleaning plus every analysis once and return all results together."""
import pandas as pd

from . import behaviour, cleaning, config as C, experiment, forecast, metrics, scenarios


def run_all():
    data = cleaning.run()
    raw, delivered, grid = data["raw"], data["delivered"], data["store_nights"]
    post = delivered[delivered["since_launch"]]
    night = post[post["is_night"]]
    users = experiment.user_table(delivered, raw["experiment"], raw["customers"])
    weekly_forecast, scores, method = forecast.forecast(forecast.daily_night_orders(delivered))
    city_forecasts = pd.concat([
        forecast.forecast(forecast.daily_night_orders(delivered, city))[0].assign(city=city)
        for city in sorted(delivered["city"].unique())])
    weekly_volume = delivered.groupby(["week", "period"]).size().unstack().reset_index()

    data.update(
        answers=metrics.business_answers(delivered, raw["experiment"], data["log"]),
        by_period=metrics.unit_economics(post, "period"),
        by_band=metrics.unit_economics(post, "hour_band"),
        by_city=metrics.unit_economics(post, ["city", "period"]),
        by_store=metrics.unit_economics(night, ["store_id", "city"]),
        weekly=metrics.unit_economics(delivered, ["week", "period"]),
        weekly_volume=weekly_volume,
        users=users,
        balance=experiment.balance_table(users),
        experiment_results=experiment.results_table(users),
        adjusted=experiment.adjusted_effect(users),
        weekly_effect=experiment.weekly_effect(users),
        novelty=experiment.novelty_test(users),
        breakeven=scenarios.breakeven(delivered, grid),
        scenarios=scenarios.city_scenarios(delivered, grid, raw["experiment"], raw["customers"]),
        behaviour=behaviour.night_user_day_orders(users),
        forecast=weekly_forecast, forecast_scores=scores, forecast_method=method,
        city_forecasts=city_forecasts,
    )
    return data
