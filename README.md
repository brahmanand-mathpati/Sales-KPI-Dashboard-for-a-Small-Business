# Shop sales review: sales and KPI dashboard

A Streamlit dashboard that turns a small shop's billing export into answers: what sells, what loses money, which days are slow and whether customers come back.

**[Open the live demo](https://sales-kpi-dashboard-for-a-small-business-project.streamlit.app/)** (a free Streamlit app, so it may need a moment to wake up)

The demo runs on **made-up data** for a shop with two branches and online sales, December 2024 to November 2026. Please don't upload real sales data to it.

![Summary and headline KPIs](docs/images/overview.png)

## The problem

A shop owner has months of sales in Excel or a billing app and decides stock, prices and staffing by guesswork. The export also has duplicate lines, missing prices and the same product typed three ways, so totals taken straight from it are wrong.

## Findings in the sample data

For the 12 months to 30 November 2026:

| Question | Answer |
| --- | --- |
| How much was sold? | $109,958 revenue, 9.1% more than the 12 months before, at a 40.8% margin |
| What earns the most? | Filter Coffee 250g, $5,600 profit |
| What loses money? | Laundry Powder 1kg and Mineral Water 1L sell below cost, losing $313.34 together |
| Which days matter? | Saturday averages $442, more than twice Monday's $213 |

![Top products and loss-making products](docs/images/products.png)

## Features

- A written summary of the selected period above the charts
- Eight KPIs, with four headline figures compared against the previous period
- Filters for date range, category and branch that apply to every chart
- Excel export for the tables
- A **Data check** tab listing each row left out and the reason
- Light and dark themes, and a layout that works on a phone

## Data cleaning

The sample export has 20,085 rows. The cleaning step uses 19,970 of them and lists the other 115 (duplicates, missing dates, missing prices).

| Problem in the export | Treatment |
| --- | --- |
| Product names with different capitals or spacing (250 rows) | One spelling |
| Missing category (60 rows) | Taken from the same product |
| Missing unit cost (40 rows) | The product's usual cost |
| Negative quantity (90 rows) | Kept as a return and subtracted |
| Customer names, phone numbers | Names become codes; other columns are dropped |

Every formula and rule is written in plain language in the [KPI definition sheet](docs/KPI_DEFINITIONS.md), which the business owner is meant to approve before the build.

## Checks

The tests in [tests/](tests/test_dashboard.py):

- recalculate revenue, profit and orders from the raw file without pandas and compare them with the dashboard's numbers
- clean and summarise 100,000 rows in under 5 seconds
- confirm that the date, category and branch filters change the figures
- cover date formats such as 03/04/2026, Superstore-style headings and formula injection in Excel exports

## Tools

Python, pandas, Streamlit, Plotly, openpyxl and pytest.

## Run it locally (Windows)

```powershell
git clone https://github.com/brahmanand-mathpati/Sales-KPI-Dashboard-for-a-Small-Business.git
```

```powershell
cd Sales-KPI-Dashboard-for-a-Small-Business
```

```powershell
.\run_dashboard.bat
```

The first run creates `.venv`, installs the packages and opens the dashboard in your browser.

Other commands, from the project folder:

```powershell
.\.venv\Scripts\python.exe -m pytest
```

```powershell
.\.venv\Scripts\python.exe scripts\clean_data.py
```

```powershell
.\.venv\Scripts\python.exe scripts\make_sample_data.py
```

The first runs the tests, the second writes the cleaned dataset to `data/clean/`, and the third recreates the sample data.

## Your own data

Put CSV or Excel files in `data/raw/`, which git ignores. Superstore and Online Retail headings are recognised, and other headings can be mapped in `columns.toml` (see the [user guide](docs/USER_GUIDE.md)). Online Retail has no cost column, so profit shows as "n/a".

## Project layout

| Path | Contents |
| --- | --- |
| `app.py` | Dashboard page |
| `sales_kpi/` | Cleaning rules, KPI formulas, summary sentences, Excel export |
| `scripts/` | Sample-data generator and cleaned-dataset writer |
| `tests/` | Number, filter and speed tests |
| `docs/` | [KPI sheet](docs/KPI_DEFINITIONS.md), [user guide](docs/USER_GUIDE.md), [data dictionary](docs/DATA_DICTIONARY.md) |

## Limits

- No live connection to billing software; data arrives as a monthly export.
- No forecasting.
- Two identical lines on one invoice are treated as a duplicate. Check that the till doesn't write such lines on purpose.
