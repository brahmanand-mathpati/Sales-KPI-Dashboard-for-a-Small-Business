"""Plain-language findings for the summary box. Every figure comes from metrics."""

from collections.abc import Callable

import pandas as pd

from sales_kpi import metrics


def _names(items: list[str]) -> str:
    if len(items) <= 2:
        return " and ".join(items)
    return f"{items[0]}, {items[1]} and {len(items) - 2} more"


def findings(view: pd.DataFrame, before: dict, money: Callable[..., str]) -> list[str]:
    """Up to four sentences about the selected sales. `before` holds the KPIs of
    the earlier period, or is empty when there is nothing to compare with."""
    now = metrics.kpis(view)
    out = []

    sentence = f"Revenue was **{money(now['revenue'])}**"
    previous = before.get("revenue")
    if previous and previous > 0:
        change = (now["revenue"] - previous) / previous
        if abs(change) < 0.0005:
            sentence += ", level with the period before"
        else:
            sentence += f", {'up' if change > 0 else 'down'} {abs(change):.1%} on the period before"
    if now["margin"] is not None:
        sentence += f". Profit was {money(now['profit'])}, a {now['margin']:.1%} margin"
    out.append(sentence + ".")

    products = metrics.totals_by(view, "product")
    field = "profit" if now["profit"] is not None else "revenue"
    best = products.dropna(subset=[field]).sort_values(field, ascending=False).head(1)
    if len(best) and best[field].iloc[0] > 0:
        verb = "earned the most profit" if field == "profit" else "brought in the most revenue"
        out.append(f"**{best['product'].iloc[0]}** {verb}: {money(best[field].iloc[0])}.")

    if now["profit"] is not None:
        losing = products[products["profit"] < 0].sort_values("profit")
        if len(losing):
            out.append(
                f"**{_names(list(losing['product']))}** sold below cost and lost "
                f"{money(-losing['profit'].sum(), 2)}."
            )
        else:
            out.append("No product sold below cost.")

    days = metrics.by_weekday(view)
    if len(days) > 1:
        busy = days.loc[days["average_revenue"].idxmax()]
        slow = days.loc[days["average_revenue"].idxmin()]
        if busy["weekday"] != slow["weekday"]:
            out.append(
                f"**{busy['weekday']}** is the busiest day ({money(busy['average_revenue'])} on average) "
                f"and **{slow['weekday']}** the slowest ({money(slow['average_revenue'])})."
            )
    return out
