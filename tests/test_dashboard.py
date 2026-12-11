import csv
import io
import sys
import time
from datetime import date
from pathlib import Path

import openpyxl
import pandas as pd
import pytest
from streamlit.testing.v1 import AppTest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from sales_kpi import cleaning, insights, metrics  # noqa: E402
from sales_kpi.export import to_excel  # noqa: E402

SAMPLE = ROOT / "data" / "sample" / "sales_export.csv"


def raw(rows):
    columns = ["Invoice No", "Invoice Date", "Product", "Category", "Quantity", "Unit Price", "Unit Cost",
               "Customer ID"]
    return pd.DataFrame(rows, columns=columns, dtype=str)


@pytest.fixture
def small():
    return cleaning.clean([raw([
        ["1", "2026-01-05", "Tea", "Drinks", "2", "5.00", "3.00", "A"],
        ["1", "2026-01-05", "Cake", "Bakery", "1", "10.00", "12.00", "A"],
        ["2", "2026-01-12", "  TEA ", "", "1", "5.00", "", "A"],
        ["3", "2026-02-02", "Tea", "Drinks", "4", "5.00", "3.00", "B"],
        ["3", "2026-02-02", "Tea", "Drinks", "4", "5.00", "3.00", "B"],   # duplicate
        ["4", "2026-02-03", "Tea", "Drinks", "-1", "5.00", "3.00", "B"],  # return
        ["5", "", "Tea", "Drinks", "1", "5.00", "3.00", "B"],             # no date
        ["6", "2026-02-04", "Tea", "Drinks", "1", "", "3.00", "B"],       # no price
    ])])


def test_cleaning(small):
    assert sorted(small.rejected["reason"]) == ["Duplicate line", "Missing or unreadable date", "Missing price"]
    assert set(small.data["product"]) == {"Tea", "Cake"}
    assert set(small.data.loc[small.data["product"] == "Tea", "category"]) == {"Drinks"}


def test_kpis_by_hand(small):
    k = metrics.kpis(small.data)
    assert k["revenue"] == 10 + 10 + 5 + 20 - 5
    assert k["profit"] == 4 - 2 + 2 + 8 - 2
    assert k["orders"] == 3  # the return-only invoice 4 is not an order
    assert k["average_order_value"] == pytest.approx(40 / 3)
    assert k["repeat_rate"] == 0.5  # A has two orders, B one
    assert k["loss_products"] == 1


def test_filters(small):
    january = metrics.filter_sales(small.data, date(2026, 1, 1), date(2026, 1, 31))
    assert metrics.kpis(january)["revenue"] == 25
    bakery = metrics.filter_sales(small.data, date(2026, 1, 1), date(2026, 12, 31), categories=["Bakery"])
    assert metrics.kpis(bakery)["revenue"] == 10
    none = metrics.filter_sales(small.data, date(2026, 1, 1), date(2026, 12, 31), branches=["Elsewhere"])
    assert none.empty


def test_summary_sentences(small):
    money = lambda value, decimals=0: f"{value:,.{decimals}f}"  # noqa: E731
    revenue, best, loss, days = insights.findings(small.data, {"revenue": 20.0}, money)
    assert "**40**, up 100.0% on the period before" in revenue and "25.0% margin" in revenue
    assert best.startswith("**Tea**")
    assert loss == "**Cake** sold below cost and lost 2.00."
    assert "**Monday** is the busiest day" in days


def test_monthly_orders(small):
    trend = metrics.monthly(small.data, date(2026, 1, 1), date(2026, 3, 31))
    assert trend["orders"].tolist() == [2, 1, 0]


def test_previous_period():
    assert metrics.previous_period(date(2026, 3, 1), date(2026, 3, 31)) == (date(2026, 1, 29), date(2026, 2, 28))


@pytest.mark.parametrize("values, day_first, expected", [
    (["03/04/2026"], True, "2026-04-03"),
    (["03/04/2026"], False, "2026-03-04"),
    (["03/04/2026", "11/25/2026"], True, "2026-03-04"),  # file proves month first
    (["2026-04-03 14:30"], True, "2026-04-03"),
    (["03-Apr-2026"], True, "2026-04-03"),
])
def test_dates(values, day_first, expected):
    parsed = cleaning.parse_dates(pd.Series(values), day_first)
    assert parsed.iloc[0] == pd.Timestamp(expected)


def test_export_with_totals_only_and_names():
    """Superstore-style headings: Sales and Profit given, customer names hidden."""
    superstore = pd.DataFrame({
        "Order ID": ["X1"], "Order Date": ["11/25/2026"], "Product Name": ["Chair"], "Category": ["Furniture"],
        "Region": ["West"], "Quantity": ["2"], "Sales": ["$1,200.50"], "Profit": ["-20"],
        "Customer Name": ["Jane Doe"], "Phone": ["000"],
    })
    result = cleaning.clean([superstore])
    row = result.data.iloc[0]
    assert (row["revenue"], row["profit"], row["branch"]) == (1200.50, -20, "West")
    assert "Jane" not in result.data.to_csv()
    assert "Phone" not in result.data.columns


def test_missing_columns_message():
    with pytest.raises(ValueError, match="order_id"):
        cleaning.clean([pd.DataFrame({"Date": ["2026-01-01"], "Item": ["x"], "Price": ["1"]})])


def test_excel_export_neutralises_formulas():
    book = openpyxl.load_workbook(io.BytesIO(to_excel(pd.DataFrame({"product": ["=1+1"], "revenue": [-2.5]}))))
    sheet = book.active
    assert sheet["A2"].data_type == "s"
    assert sheet["B2"].value == -2.5


def test_headline_numbers_match_the_source_file():
    """100% check of revenue, profit and orders, recalculated without pandas."""
    result = cleaning.clean([cleaning.read_export(SAMPLE, SAMPLE.name)])
    with SAMPLE.open(encoding="utf-8-sig", newline="") as handle:
        rows = list(csv.DictReader(handle))

    usual_cost = {}
    for r in rows:
        if r["Unit Cost"]:
            usual_cost[" ".join(r["Product"].split()).lower()] = float(r["Unit Cost"])  # constant per product

    seen, orders, revenue, profit = set(), set(), 0.0, 0.0
    for r in rows:
        name = " ".join(r["Product"].split()).lower()
        if not (r["Invoice Date"] and r["Unit Price"]):
            continue
        quantity, price = int(r["Quantity"]), float(r["Unit Price"])
        key = (r["Invoice No"], r["Invoice Date"], r["Branch"], name, quantity, price, r["Customer ID"])
        if key in seen:
            continue
        seen.add(key)
        revenue += quantity * price
        profit += quantity * (price - float(r["Unit Cost"] or usual_cost[name]))
        if quantity > 0:
            orders.add((r["Branch"], r["Invoice No"]))

    k = metrics.kpis(result.data)
    assert k["revenue"] == pytest.approx(revenue, abs=0.01)
    assert k["profit"] == pytest.approx(profit, abs=0.01)
    assert k["orders"] == len(orders)
    assert result.rows_in == len(result.data) + len(result.rejected)


def test_100k_rows_is_fast():
    sample = cleaning.read_export(SAMPLE, SAMPLE.name)
    big = pd.concat([sample] * (100_000 // len(sample) + 1), ignore_index=True).head(100_000)
    big["Invoice No"] = big["Invoice No"] + "-" + (big.index // len(sample)).astype(str)
    started = time.perf_counter()
    data = cleaning.clean([big]).data
    metrics.kpis(data)
    metrics.totals_by(data, "product")
    metrics.monthly(data, date(2025, 1, 1), date(2026, 11, 30))
    metrics.by_weekday(data)
    assert time.perf_counter() - started < 5


def test_app_runs_and_filters_change_the_numbers():
    app = AppTest.from_file(str(ROOT / "app.py"), default_timeout=60).run()
    assert not app.exception and not app.error
    revenue = lambda: next(m.value for m in app.metric if m.label == "Revenue")  # noqa: E731
    everything = revenue()
    app.multiselect[0].select("Bakery").run()
    one_category = revenue()
    app.multiselect[1].select("Online").run()
    one_branch = revenue()
    app.date_input[0].set_value((date(2026, 11, 1), date(2026, 11, 30))).run()
    assert not app.exception
    assert len({everything, one_category, one_branch, revenue()}) == 4
