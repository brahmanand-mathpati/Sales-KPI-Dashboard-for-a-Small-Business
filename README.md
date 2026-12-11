# Sales & KPI dashboard for a small business

**Live demo:** https://sales-kpi-dashboard-for-a-small-business-project.streamlit.app/

A local Streamlit dashboard that turns a billing-app export into answers: what sells, what loses
money, which days are slow, and whether customers return.

The included data is **made up** (a small shop with two branches and online sales, December 2024 to November 2026).

## Quick start (Windows)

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

## Commands

All commands are run from the project folder in PowerShell.

Create the environment (once):

```powershell
py -3 -m venv .venv
```

Install the packages:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

Start the dashboard:

```powershell
.\.venv\Scripts\python.exe -m streamlit run app.py
```

Write the cleaned dataset to `data/clean/`:

```powershell
.\.venv\Scripts\python.exe scripts\clean_data.py
```

Run the tests:

```powershell
.\.venv\Scripts\python.exe -m pytest
```

Recreate the made-up sample data:

```powershell
.\.venv\Scripts\python.exe scripts\make_sample_data.py
```

## What is here

| Path | Contents |
| --- | --- |
| `app.py` | The dashboard |
| `sales_kpi/` | Cleaning rules, KPI formulas, Excel export |
| `scripts/` | Sample-data generator; cleaned-dataset writer |
| `tests/` | Number checks, filter checks, speed check (`python -m pytest`) |
| `docs/` | [KPI sheet](docs/KPI_DEFINITIONS.md), [user guide](docs/USER_GUIDE.md), [data dictionary](docs/DATA_DICTIONARY.md) |
| `data/raw/` | Client exports (never committed) |

## Using real or public data

Put CSV or Excel files in `data/raw/`. Superstore-style and Online Retail-style headings are
recognised; other headings can be mapped in `columns.toml`. Online Retail has no cost or category,
so profit shows as "n/a" there.
