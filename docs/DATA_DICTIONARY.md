# Data dictionary: cleaned dataset

One row per sold or returned line. Create the file with `python scripts/clean_data.py`
(writes `data/clean/sales_clean.csv`) or export it from the **Data check** tab.

| Column | Type | Meaning |
| --- | --- | --- |
| `order_id` | text | Invoice number |
| `order_date` | date | Day of sale |
| `branch` | text | Shop, region or channel |
| `category` | text | Product category |
| `product` | text | Product name, one spelling |
| `quantity` | number | Units; negative for a return |
| `revenue` | number | Line amount |
| `profit` | number | Line profit; empty if the cost is unknown |
| `customer_id` | text | Customer code; empty for walk-ins |
