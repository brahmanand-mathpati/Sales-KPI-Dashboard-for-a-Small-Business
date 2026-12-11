"""Sales & KPI dashboard.  Run with:  streamlit run app.py"""

from pathlib import Path

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from sales_kpi import cleaning, metrics
from sales_kpi.export import to_excel

ROOT = Path(__file__).parent
RAW_DIR = ROOT / "data" / "raw"
SAMPLE = ROOT / "data" / "sample" / "sales_export.csv"
BLUE, AQUA, RED = "#2a78d6", "#1baf7a", "#e34948"

st.set_page_config(page_title="Sales dashboard", page_icon=":material/storefront:", layout="wide")


# ---------- data ----------

@st.cache_data(show_spinner="Reading and cleaning the sales data...")
def load_files(files: tuple[tuple[str, float], ...], column_map: dict, day_first: bool):
    # (path, modified time) pairs: a new or changed export refreshes the cache
    raw = [cleaning.read_export(path, path) for path, _ in files]
    return cleaning.clean(raw, column_map, day_first)


@st.cache_data(show_spinner="Reading and cleaning the sales data...")
def load_uploads(uploads: tuple[tuple[str, bytes], ...], column_map: dict, day_first: bool):
    raw = [cleaning.read_export(content, name) for name, content in uploads]
    return cleaning.clean(raw, column_map, day_first)


def raw_files() -> list[Path]:
    if not RAW_DIR.exists():
        return []
    return sorted(p for p in RAW_DIR.iterdir()
                  if p.suffix.lower() in {".csv", ".xlsx", ".xlsm", ".xls"} and not p.name.startswith("~$"))


# ---------- display helpers ----------

def money(value: float | None, decimals: int = 0) -> str:
    if value is None or pd.isna(value):
        return "n/a"
    sign = "-" if value < 0 else ""
    return f"{sign}{currency}{abs(value):,.{decimals}f}"


def percent(value: float | None) -> str:
    return "n/a" if value is None else f"{value:.1%}"


def change(now: float | None, before: float | None) -> str | None:
    if now is None or not before or before < 0:
        return None
    return f"{(now - before) / before:+.1%}"


def style(figure: go.Figure, height: int = 320) -> go.Figure:
    figure.update_layout(
        height=height, margin=dict(l=0, r=0, t=8, b=0), bargap=0.35, bargroupgap=0.08,
        legend=dict(orientation="h", y=1.12, x=0, title=None), barcornerradius=4,
    )
    return figure


def chart(figure: go.Figure) -> None:
    st.plotly_chart(figure, config={"displayModeBar": False})


def table(df: pd.DataFrame, name: str, columns: dict | None = None) -> None:
    """A table with its Excel download underneath."""
    st.dataframe(df, hide_index=True, column_config=columns)
    st.download_button(
        "Export to Excel", data=lambda: to_excel(df, name), file_name=f"{name}.xlsx",
        icon=":material/download:", key=f"export_{name}", on_click="ignore",
        mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    )


def columns_config() -> dict:
    # the "dollar" preset puts the minus sign before the symbol (-$5.00)
    amount = "dollar" if currency == "$" else f"{currency}%,.2f"
    return {
        "product": "Product", "category": "Category", "branch": "Branch", "units": "Units",
        "revenue": st.column_config.NumberColumn("Revenue", format=amount),
        "profit": st.column_config.NumberColumn("Profit", format=amount),
        "margin": st.column_config.NumberColumn("Margin", format="percent"),
        "month": st.column_config.DateColumn("Month", format="MMM YYYY"),
        "weekday": "Day",
        "average_revenue": st.column_config.NumberColumn("Average revenue per day", format=amount),
        "trading_days": "Trading days",
        "customer_id": "Customer", "orders": "Orders",
        "order_id": "Invoice", "quantity": "Quantity", "customer": "Customer",
        "unit_price": "Unit price", "unit_cost": "Unit cost",
        "order_date": st.column_config.DateColumn("Date", format="DD MMM YYYY"),
    }


# ---------- sidebar: source and filters ----------

with st.sidebar:
    st.header("Filters")
    filters = st.container()
    with st.expander("Data source and settings", icon=":material/settings:"):
        uploads = st.file_uploader("Open an export (CSV or Excel)", type=["csv", "xlsx", "xlsm", "xls"],
                                   accept_multiple_files=True)
        currency = st.text_input("Currency symbol", "$", max_chars=4)
        day_first = st.toggle("Dates are day/month/year", value=True,
                              help="Only used when the file itself cannot tell, e.g. 03/04/2026.")

column_map = cleaning.load_column_map(ROOT / "columns.toml")
files = raw_files()
try:
    if uploads:
        result = load_uploads(tuple((u.name, u.getvalue()) for u in uploads), column_map, day_first)
        source = ", ".join(u.name for u in uploads)
    else:
        chosen = files or [SAMPLE]
        result = load_files(tuple((str(p), p.stat().st_mtime) for p in chosen), column_map, day_first)
        source = f"{len(files)} file(s) in data/raw" if files else "made-up sample data"
except Exception as error:  # show the owner a message, not a traceback
    st.error(f"Could not load the data. {error}", icon=":material/error:")
    st.stop()

data = result.data
if data.empty:
    st.error("No usable rows in this data. Check the export and try again.", icon=":material/error:")
    st.stop()

first_day, last_day = data["order_date"].min().date(), data["order_date"].max().date()
with filters:
    picked = st.date_input(
        "Date range", value=(max(first_day, (data["order_date"].max() - pd.DateOffset(months=12)
                                             + pd.DateOffset(days=1)).date()), last_day),
        min_value=first_day, max_value=last_day, format="DD/MM/YYYY",
    )
    categories = st.multiselect("Category", sorted(data["category"].unique()), placeholder="All categories")
    branches = st.multiselect("Branch", sorted(data["branch"].unique()), placeholder="All branches")

if len(picked) != 2:
    st.info("Pick an end date to finish the date range.", icon=":material/date_range:")
    st.stop()
start, end = picked
view = metrics.filter_sales(data, start, end, categories, branches)


# ---------- page ----------

st.title("Sales dashboard")
st.caption(f"{start:%d %b %Y} to {end:%d %b %Y} · Data: {source} · Latest sale: {last_day:%d %b %Y}")

dashboard, quality = st.tabs(["Dashboard", "Data check"])

with dashboard:
    if view.empty:
        st.info("No sales match these filters.", icon=":material/filter_alt_off:")
    else:
        now = metrics.kpis(view)
        before_start, before_end = metrics.previous_period(start, end)
        # compare only when the earlier period is fully inside the data
        before = (metrics.kpis(metrics.filter_sales(data, before_start, before_end, categories, branches))
                  if before_start >= first_day else {})

        with st.container(horizontal=True):
            st.metric("Revenue", money(now["revenue"]), change(now["revenue"], before.get("revenue")), border=True)
            st.metric("Profit", money(now["profit"]), change(now["profit"], before.get("profit")), border=True)
            st.metric("Orders", f"{now['orders']:,}", change(now["orders"], before.get("orders")), border=True)
            st.metric("Average order value", money(now["average_order_value"], 2),
                      change(now["average_order_value"], before.get("average_order_value")), border=True)
        with st.container(horizontal=True):
            st.metric("Profit margin", percent(now["margin"]), border=True)
            st.metric("Units sold", f"{now['units']:,.0f}", border=True)
            st.metric("Repeat customers", percent(now["repeat_rate"]), border=True)
            st.metric("Products losing money",
                      "n/a" if now["loss_products"] is None else str(now["loss_products"]), border=True)
        st.caption(f"Arrows compare with {before_start:%d %b %Y} to {before_end:%d %b %Y}."
                   if before else "No comparison: the data does not cover an equal earlier period.")

        # 1. top products
        products = metrics.totals_by(view, "product")
        has_profit = now["profit"] is not None
        with st.container(border=True):
            st.subheader("Which products sell and earn the most?")
            measures = ["Profit", "Revenue", "Units"] if has_profit else ["Revenue", "Units"]
            measure = st.segmented_control("Rank by", measures, default=measures[0], required=True)
            field = measure.lower()
            ranked = products.dropna(subset=[field]).sort_values(field, ascending=False)
            top = ranked.head(10).iloc[::-1]
            number = ":,.0f" if field == "units" else ":,.2f"
            prefix = "" if field == "units" else currency
            figure = go.Figure(go.Bar(
                x=top[field], y=top["product"], orientation="h",
                marker_color=[RED if v < 0 else BLUE for v in top[field]],
                hovertemplate=f"%{{y}}<br>{measure}: {prefix}%{{x{number}}}<extra></extra>",
            ))
            figure.update_xaxes(tickprefix=prefix)
            chart(style(figure, 360))
            with st.expander("All products"):
                table(ranked, "products", columns_config())

        # which products lose money
        if has_profit:
            losing = products[products["profit"] < 0].sort_values("profit")
            with st.container(border=True):
                st.subheader("Which products lose money?")
                if losing.empty:
                    st.write("No product made a loss in this selection.")
                else:
                    st.write(f"{len(losing)} product(s) sold for less than they cost, "
                             f"losing {money(-losing['profit'].sum(), 2)} in total. Review their price or supplier.")
                    table(losing, "loss_making_products", columns_config())

        left, right = st.columns(2)

        # 2. monthly trend
        trend = metrics.monthly(view, start, end)
        with left, st.container(border=True, height="stretch"):
            st.subheader("How are sales changing month by month?")
            figure = go.Figure(go.Bar(x=trend["month"], y=trend["revenue"], name="Revenue", marker_color=BLUE,
                                      hovertemplate=f"{currency}%{{y:,.2f}}"))
            if has_profit:
                figure.add_bar(x=trend["month"], y=trend["profit"], name="Profit", marker_color=AQUA,
                               hovertemplate=f"{currency}%{{y:,.2f}}")
            figure.update_layout(hovermode="x unified", showlegend=True)
            figure.update_xaxes(tickformat="%b %y", hoverformat="%B %Y")
            figure.update_yaxes(tickprefix=currency)
            chart(style(figure))
            if start.day != 1 or (pd.Timestamp(end) + pd.Timedelta(days=1)).day != 1:
                st.caption("The first or last month is only partly inside the date range.")
            with st.expander("Table"):
                table(trend, "monthly_trend", columns_config())

        # 3. best days
        weekdays = metrics.by_weekday(view)
        with right, st.container(border=True, height="stretch"):
            st.subheader("Which days are busy and which are slow?")
            figure = go.Figure(go.Bar(
                x=weekdays["weekday"], y=weekdays["average_revenue"], marker_color=BLUE,
                hovertemplate=f"%{{x}}<br>Average: {currency}%{{y:,.2f}}<extra></extra>",
            ))
            figure.update_yaxes(tickprefix=currency)
            chart(style(figure))
            if len(weekdays) > 1:
                best = weekdays.loc[weekdays["average_revenue"].idxmax()]
                worst = weekdays.loc[weekdays["average_revenue"].idxmin()]
                st.caption(f"Average revenue per trading day. Best: {best['weekday']}. Slowest: {worst['weekday']}.")
            with st.expander("Table"):
                table(weekdays, "weekdays", columns_config())

        left, right = st.columns(2)

        # 4. profit by category
        by_category = metrics.totals_by(view, "category")
        field = "profit" if has_profit else "revenue"
        with left, st.container(border=True, height="stretch"):
            st.subheader(f"{field.title()} by category")
            ordered = by_category.sort_values(field)
            figure = go.Figure(go.Bar(
                x=ordered[field], y=ordered["category"], orientation="h",
                marker_color=[RED if v < 0 else BLUE for v in ordered[field]],
                hovertemplate=f"%{{y}}<br>{field.title()}: {currency}%{{x:,.2f}}<extra></extra>",
            ))
            figure.update_xaxes(tickprefix=currency)
            chart(style(figure))
            with st.expander("Table"):
                table(by_category, "categories", columns_config())

        # 5. repeat customers
        customers = metrics.customer_orders(view)
        with right, st.container(border=True, height="stretch"):
            st.subheader("Do customers come back?")
            if customers.empty:
                st.write("The data has no customer codes, so this cannot be answered.")
            else:
                repeat = customers[customers["orders"] >= 2]
                st.write(f"**{len(repeat):,}** of {len(customers):,} known customers ordered more than once.")
                buckets = pd.cut(customers["orders"], [0, 1, 3, 9, float("inf")],
                                 labels=["1 order", "2-3", "4-9", "10 or more"]).value_counts(sort=False)
                figure = go.Figure(go.Bar(
                    x=list(buckets.index), y=buckets.values, marker_color=BLUE,
                    hovertemplate="%{x}: %{y:,} customers<extra></extra>",
                ))
                chart(style(figure, 240))
                known = view["customer_id"].notna().mean()
                st.caption(f"{known:.0%} of sales lines have a customer code; walk-in sales are left out.")
                with st.expander("Customer table"):
                    table(customers, "customers", columns_config())

        if len(view["branch"].unique()) > 1:
            with st.container(border=True):
                st.subheader("Branches compared")
                table(metrics.totals_by(view, "branch"), "branches", columns_config())

        with st.expander("All sales lines in this selection", icon=":material/table_rows:"):
            table(view, "sales_lines", columns_config())

with quality:
    st.caption("This covers the whole data set, whatever the filters say.")
    with st.container(horizontal=True):
        st.metric("Rows in the export", f"{result.rows_in:,}", border=True)
        st.metric("Rows used", f"{len(data):,}", border=True)
        st.metric("Rows left out", f"{len(result.rejected):,}", border=True)
        st.metric("Revenue in rows used", money(data["revenue"].sum(), 2), border=True)
    for note in result.notes:
        st.markdown(f"- {note}")
    if not result.rejected.empty:
        st.subheader("Rows left out")
        summary = result.rejected.groupby("reason").agg(
            rows=("reason", "size"), revenue=("revenue", "sum")).reset_index()
        st.dataframe(summary, hide_index=True, column_config={
            "reason": "Reason", "rows": "Rows",
            "revenue": st.column_config.NumberColumn("Revenue in these rows", format=f"{currency}%,.2f")})
        st.write("Check these with the person who sends the export:")
        table(result.rejected, "rows_left_out", columns_config() | {"reason": "Reason"})
    st.subheader("Cleaned data set")
    table(data, "cleaned_sales", columns_config())
