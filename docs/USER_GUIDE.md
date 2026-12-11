# User guide

## Open the dashboard

Double-click `run_dashboard.bat`. It opens in your web browser. The first time takes a few
minutes and needs internet. After that it runs on your computer only.

Close the black window to stop it.

## Add a new month

1. Export the month's sales from your billing app as CSV or Excel.
2. Put the file in the `data\raw` folder (create it the first time). Keep the earlier months there.
3. Refresh the browser page.

Overlapping files are fine: a line that appears twice is counted once.

If `data\raw` is empty, the dashboard shows **made-up sample data**. The line under the title
always says which data you are looking at.

## Read it

- Choose the date range, category and branch on the left. Empty category or branch means "all".
- "This period in brief" states the main findings in sentences. The cards under it are the headline numbers, and each chart below answers one question.
- Every table has an **Export to Excel** button. Open the box under a chart (for example "Monthly figures" or "All products") to see it.
- After adding data, look at the **Data check** tab: it says how many rows were left out and why.

## Settings

Under "Data source and settings": change the currency symbol, open a file once without saving it
to `data\raw`, or say how to read dates like 03/04/2026.

## "Could not find these columns"

Your export uses different headings. Create a file called `columns.toml` next to `app.py`:

```toml
[columns]
order_id   = "Voucher"
order_date = "Txn Date"
product    = "Particulars"
quantity   = "Nos"
unit_price = "MRP"
unit_cost  = "Landing Cost"
```

The left side is the dashboard's name, the right side is your heading. Add only the ones that differ.
Others the dashboard knows: `category`, `branch`, `revenue`, `profit`, `customer`.

## Check the numbers

Compare Revenue, Profit and Orders with your own Excel totals for one month. Differences usually come
from the rules for bad rows (see the **Data check** tab and `KPI_DEFINITIONS.md`).

## Privacy

Your data stays on this computer. Names and phone numbers are not shown; if the export only has
customer names, they are replaced with codes. The files in `data\raw` still contain whatever you exported.
