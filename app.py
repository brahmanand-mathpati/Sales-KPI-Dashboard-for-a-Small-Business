"""Sales & KPI dashboard.  Run with:  streamlit run app.py"""

from pathlib import Path

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from sales_kpi import cleaning, insights, metrics
from sales_kpi.export import to_excel

ROOT = Path(__file__).parent
RAW_DIR = ROOT / "data" / "raw"
SAMPLE = ROOT / "data" / "sample" / "sales_export.csv"
REPO = "https://github.com/brahmanand-mathpati/Sales-KPI-Dashboard-for-a-Small-Business"

st.set_page_config(page_title="Shop sales review", page_icon=":material/storefront:", layout="wide")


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

# green = money made, grey = context, red = losses only
DARK = st.context.theme.type == "dark"
GREEN = "#52b892" if DARK else "#1d6b52"
GREY = "#6f7d74" if DARK else "#839188"
RED = "#e8806a" if DARK else "#b0432f"
if DARK:
    # selected filter tags default to white text, too faint on the light green
    st.html("<style>[data-tag], [data-tag] * { color: #10201a !important; }</style>")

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
        legend=dict(orientation="h", y=1.12, x=0, title=None), barcornerradius=3,
        paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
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
                                   accept_multiple_files=True,
                                   help="On the public demo the file is sent to Streamlit's servers, "
                                        "so use test data only.")
        currency = st.text_input("Currency symbol", "$", max_chars=4)
        day_first = st.toggle("Dates are day/month/year", value=True,
                              help="Only used when the file itself cannot tell, e.g. 03/04/2026.")
    st.divider()
    st.markdown(f"Portfolio project. [Source code and notes on GitHub]({REPO})")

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

st.title("Shop sales review")
st.caption(f"{start:%d %b %Y} to {end:%d %b %Y} · Data: {source} · Latest sale: {last_day:%d %b %Y}")

dashboard, quality = st.tabs(["Dashboard", "Data check"])

with dashboard:
    if view.empty:
        st.info("No sales match these filters. Widen the date range or clear a filter.",
                icon=":material/filter_alt_off:")
    else:
        now = metrics.kpis(view)
        before_start, before_end = metrics.previous_period(start, end)
        # compare only when the earlier period is fully inside the data
        before = (metrics.kpis(metrics.filter_sales(data, before_start, before_end, categories, branches))
                  if before_start >= first_day else {})
        trend = metrics.monthly(view, start, end)
        has_profit = now["profit"] is not None

        # the answer first, the evidence below
        with st.container(border=True):
            st.subheader("This period in brief")
            lines = insights.findings(view, before, money)
            # a bare $ would start a formula in Markdown
            st.markdown("\n".join(f"- {line}" for line in lines).replace("$", "\\$"))

        spark = len(trend) > 1
        # four in one row on laptops, stacked on phones
        headline = [
            ("Revenue", "revenue", trend["revenue"], 0),
            ("Profit", "profit", trend["profit"].fillna(0), 0),
            ("Orders", "orders", trend["orders"], None),
            ("Average order value", "average_order_value",
             (trend["revenue"] / trend["orders"].where(trend["orders"] > 0)).fillna(0), 2),
        ]
        for column, (label, key, series, decimals) in zip(st.columns(4), headline):
            value = f"{now[key]:,}" if decimals is None else money(now[key], decimals)
            column.metric(label, value, change(now[key], before.get(key)), border=True,
                          chart_data=series.round(2).tolist() if spark else None, chart_type="line")
        with st.container(horizontal=True):
            st.metric("Profit margin", percent(now["margin"]))
            st.metric("Units sold", f"{now['units']:,.0f}")
            st.metric("Repeat customers", percent(now["repeat_rate"]))
            st.metric("Products losing money",
                      "n/a" if now["loss_products"] is None else str(now["loss_products"]))
        compared = (f"Arrows compare with {before_start:%d %b %Y} to {before_end:%d %b %Y}."
                    if before else "No comparison: the data does not cover an equal earlier period.")
        st.caption(f"{compared} Small lines show the month-by-month shape." if spark else compared)

        # 1. monthly trend
        st.divider()
        st.subheader("How are sales changing month by month?")
        figure = go.Figure(go.Bar(x=trend["month"], y=trend["revenue"], name="Revenue", marker_color=GREY,
                                  hovertemplate=f"{currency}%{{y:,.2f}}"))
        if has_profit:
            figure.add_bar(x=trend["month"], y=trend["profit"], name="Profit", marker_color=GREEN,
                           hovertemplate=f"{currency}%{{y:,.2f}}")
        figure.update_layout(hovermode="x unified", showlegend=True)
        figure.update_xaxes(tickformat="%b %y", hoverformat="%B %Y", dtick="M1" if len(trend) <= 14 else None)
        figure.update_yaxes(tickprefix=currency)
        chart(style(figure))
        if start.day != 1 or (pd.Timestamp(end) + pd.Timedelta(days=1)).day != 1:
            st.caption("The first or last month is only partly inside the date range.")
        with st.expander("Monthly figures"):
            table(trend, "monthly_trend", columns_config())

        # 2. products: what earns, what loses
        st.divider()
        products = metrics.totals_by(view, "product")
        left, right = st.columns([3, 2], gap="large")
        with left:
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
                marker_color=[RED if v < 0 else GREEN for v in top[field]],
                hovertemplate=f"%{{y}}<br>{measure}: {prefix}%{{x{number}}}<extra></extra>",
            ))
            figure.update_xaxes(tickprefix=prefix)
            chart(style(figure, 360))
            with st.expander("All products"):
                table(ranked, "products", columns_config())
        with right:
            st.subheader("Which products lose money?")
            if not has_profit:
                st.write("The data has no costs, so profit cannot be worked out.")
            else:
                losing = products[products["profit"] < 0].sort_values("profit")
                if losing.empty:
                    st.write("No product made a loss in this selection.")
                else:
                    for row in losing.head(5).itertuples():
                        with st.container(border=True):
                            st.markdown(f"**{row.product}**")
                            st.markdown(
                                f":red[{money(row.profit, 2)}] on {money(row.revenue, 2)} of sales "
                                f"({row.margin:.1%} margin)".replace("$", "\\$"))
                    st.caption("Each sold for less than it cost. Check the price or the supplier.")
                    with st.expander("Loss-making products"):
                        table(losing, "loss_making_products", columns_config())

        # 3 and 4. days and categories
        st.divider()
        left, right = st.columns(2, gap="large")
        weekdays = metrics.by_weekday(view)
        with left:
            st.subheader("Which days are busy and which are slow?")
            top_day = weekdays["average_revenue"].max()
            figure = go.Figure(go.Bar(
                x=weekdays["weekday"].str[:3], y=weekdays["average_revenue"], customdata=weekdays["weekday"],
                marker_color=[GREEN if v == top_day else GREY for v in weekdays["average_revenue"]],
                hovertemplate=f"%{{customdata}}<br>Average: {currency}%{{y:,.2f}}<extra></extra>",
            ))
            figure.update_yaxes(tickprefix=currency)
            chart(style(figure))
            st.caption("Average revenue per trading day. The busiest day is in green.")
            with st.expander("Day figures"):
                table(weekdays, "weekdays", columns_config())

        by_category = metrics.totals_by(view, "category")
        field = "profit" if has_profit else "revenue"
        with right:
            st.subheader(f"{field.title()} by category")
            ordered = by_category.sort_values(field)
            figure = go.Figure(go.Bar(
                x=ordered[field], y=ordered["category"], orientation="h",
                marker_color=[RED if v < 0 else GREEN for v in ordered[field]],
                text=[money(v) for v in ordered[field]], textposition="outside", cliponaxis=False,
                hovertemplate=f"%{{y}}<br>{field.title()}: {currency}%{{x:,.2f}}<extra></extra>",
            ))
            # room at the ends for the figures written beside the bars
            low, high = min(0, ordered[field].min()), max(0, ordered[field].max())
            figure.update_xaxes(visible=False, range=[low * 1.3, high * 1.22])
            chart(style(figure))
            with st.expander("Category figures"):
                table(by_category, "categories", columns_config())

        # 5. repeat customers
        st.divider()
        st.subheader("Do customers come back?")
        customers = metrics.customer_orders(view)
        if customers.empty:
            st.write("The data has no customer codes, so this cannot be answered.")
        else:
            left, right = st.columns([2, 3], gap="large")
            repeat = customers[customers["orders"] >= 2]
            with left:
                st.write(f"**{len(repeat):,}** of {len(customers):,} known customers ordered more than once.")
                buckets = pd.cut(customers["orders"], [0, 1, 3, 9, float("inf")],
                                 labels=["1 order", "2-3", "4-9", "10 or more"]).value_counts(sort=False)
                figure = go.Figure(go.Bar(
                    x=list(buckets.index), y=buckets.values,
                    marker_color=[GREY, GREEN, GREEN, GREEN],
                    hovertemplate="%{x}: %{y:,} customers<extra></extra>",
                ))
                chart(style(figure, 260))
                known = view["customer_id"].notna().mean()
                st.caption(f"{known:.0%} of sales lines have a customer code; walk-in sales are left out.")
            with right:
                st.write("Most frequent customers")
                st.dataframe(customers.head(8), hide_index=True, column_config=columns_config())
                with st.expander("All customers"):
                    table(customers, "customers", columns_config())

        if len(view["branch"].unique()) > 1:
            st.divider()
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
