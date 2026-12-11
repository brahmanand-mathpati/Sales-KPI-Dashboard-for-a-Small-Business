# KPI definition sheet

The owner approves this sheet on Day 1. A change to a formula after sign-off is a change request.

All numbers respect the three filters: date range, category, branch.

| # | KPI | Plain-language formula |
| --- | --- | --- |
| 1 | Revenue | Add up the line amounts (quantity × unit price, or the export's own sales column). Returns are subtracted. |
| 2 | Profit | Revenue minus quantity × unit cost, or the export's own profit column. Lines with no known cost are left out of profit only. |
| 3 | Orders | Number of different invoices (per branch) with at least one sold item. A return-only invoice is not an order. |
| 4 | Average order value | Revenue ÷ Orders. Revenue is after returns. |
| 5 | Profit margin | Profit ÷ the revenue of the lines whose cost is known. |
| 6 | Units sold | Total quantity, after returns. |
| 7 | Repeat customers | Customers with 2 or more orders ÷ all customers with a code. Counted inside the selected filters. |
| 8 | Products losing money | Number of products whose total profit is below zero. |

## The 5 business questions

| Question | Where on the dashboard |
| --- | --- |
| Which products are on top? | "Which products sell and earn the most?" (rank by profit, revenue or units) |
| What is the monthly trend? | "How are sales changing month by month?" |
| Which days are best and slowest? | "Which days are busy and which are slow?" Average revenue per day the shop traded. |
| Which category makes the profit? | "Profit by category" |
| Do customers come back? | "Do customers come back?" |

The arrows on the top cards compare with the period of the same length just before the selected one.
They are hidden when the data does not reach back that far.

## Rules for bad rows

Agree these with the owner too. Left-out rows are listed with their reason on the **Data check** tab.

| Problem | What happens |
| --- | --- |
| No invoice number, product name or date | Left out |
| Quantity empty or zero | Left out |
| No price and no sales amount | Left out |
| Same invoice, date, branch, product, quantity, amount and customer twice | Second one left out |
| Negative quantity | Kept as a return |
| Same product spelled differently (capitals, extra spaces) | Most common spelling used |
| No category | Taken from the same product elsewhere, else "Uncategorised" |
| No unit cost | The product's usual (median) cost is used, if it has one |
| No branch | "Main" |

Note on duplicates: if the till writes two identical lines for one invoice on purpose
(the same item scanned twice), the second would be left out. Check the client's export for this.

## Sign-off

| | Name | Date |
| --- | --- | --- |
| Owner | | |
| Builder | | |
