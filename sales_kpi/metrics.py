"""KPI formulas. Each one is described in docs/KPI_DEFINITIONS.md."""

from datetime import date, timedelta

import pandas as pd

WEEKDAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]


def filter_sales(df: pd.DataFrame, start: date, end: date,
                 categories: list[str] | None = None, branches: list[str] | None = None) -> pd.DataFrame:
    """Rows from `start` to `end` inclusive. An empty list means "all"."""
    keep = df["order_date"].between(pd.Timestamp(start), pd.Timestamp(end))
    if categories:
        keep &= df["category"].isin(categories)
    if branches:
        keep &= df["branch"].isin(branches)
    return df[keep]


def previous_period(start: date, end: date) -> tuple[date, date]:
    """The period of the same length that ends the day before `start`."""
    length = end - start
    return start - timedelta(days=1) - length, start - timedelta(days=1)


def _sales_lines(df: pd.DataFrame) -> pd.DataFrame:
    return df[df["quantity"] > 0]


def order_count(df: pd.DataFrame) -> int:
    """Invoices with at least one sold line. Return-only invoices don't count."""
    return len(_sales_lines(df)[["branch", "order_id"]].drop_duplicates())


def customer_orders(df: pd.DataFrame) -> pd.DataFrame:
    """Orders and revenue per identified customer."""
    known = df.dropna(subset=["customer_id"])
    sold = _sales_lines(known)[["customer_id", "branch", "order_id"]].drop_duplicates()
    out = pd.DataFrame({"orders": sold.groupby("customer_id").size()})
    out["revenue"] = known.groupby("customer_id")["revenue"].sum().reindex(out.index).round(2)
    return out.sort_values(["orders", "revenue"], ascending=False).reset_index()


def kpis(df: pd.DataFrame) -> dict[str, float | None]:
    """The 8 headline numbers. None means "cannot be worked out"."""
    revenue = round(float(df["revenue"].sum()), 2)
    costed = df.dropna(subset=["profit"])
    profit = round(float(costed["profit"].sum()), 2) if len(costed) else None
    costed_revenue = float(costed["revenue"].sum())
    orders = order_count(df)
    customers = customer_orders(df)
    products = costed.groupby("product")["profit"].sum()
    return {
        "revenue": revenue,
        "profit": profit,
        "orders": orders,
        "average_order_value": revenue / orders if orders else None,
        "margin": profit / costed_revenue if profit is not None and costed_revenue > 0 else None,
        "units": float(df["quantity"].sum()),
        "repeat_rate": float((customers["orders"] >= 2).mean()) if len(customers) else None,
        "loss_products": int((products.round(2) < 0).sum()) if len(costed) else None,
    }


def totals_by(df: pd.DataFrame, column: str) -> pd.DataFrame:
    """Revenue, profit and units per product / category / branch."""
    out = df.groupby(column).agg(
        revenue=("revenue", "sum"),
        profit=("profit", lambda s: s.sum(min_count=1)),
        units=("quantity", "sum"),
    )
    # margin uses only the revenue whose cost is known
    costed = df.dropna(subset=["profit"]).groupby(column)["revenue"].sum()
    out["margin"] = (out["profit"] / costed.where(costed > 0)).astype(float)
    return out.round({"revenue": 2, "profit": 2}).sort_values("revenue", ascending=False).reset_index()


def monthly(df: pd.DataFrame, start: date, end: date) -> pd.DataFrame:
    """One row per calendar month in the range, including months with no sales."""
    months = pd.period_range(start, end, freq="M")
    grouped = df.groupby(df["order_date"].dt.to_period("M"))
    sold = _sales_lines(df)
    orders = (sold.assign(_month=sold["order_date"].dt.to_period("M"))
              [["_month", "branch", "order_id"]].drop_duplicates().groupby("_month").size())
    out = pd.DataFrame(
        {"revenue": grouped["revenue"].sum(), "profit": grouped["profit"].sum(min_count=1)}
    ).reindex(months)
    out["revenue"] = out["revenue"].fillna(0)
    out["orders"] = orders.reindex(months).fillna(0).astype(int)
    out.index = out.index.to_timestamp()
    return out.round(2).rename_axis("month").reset_index()


def by_weekday(df: pd.DataFrame) -> pd.DataFrame:
    """Average revenue on a trading day, per weekday. A trading day is a date
    with at least one line, so closed days don't drag the average down."""
    daily = df.groupby("order_date")["revenue"].sum()
    grouped = daily.groupby(daily.index.day_name())
    out = pd.DataFrame({"average_revenue": grouped.mean().round(2), "trading_days": grouped.size()})
    return out.reindex(WEEKDAYS).dropna().rename_axis("weekday").reset_index()
