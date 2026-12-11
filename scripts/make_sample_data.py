"""Write a made-up shop sales export, with the usual billing-app mistakes in it.

Usage: python scripts/make_sample_data.py
"""

from pathlib import Path

import numpy as np
import pandas as pd

OUT = Path(__file__).resolve().parents[1] / "data" / "sample" / "sales_export.csv"

# category -> [(product, price, cost, popularity)]
CATALOGUE = {
    "Beverages": [
        ("Filter Coffee 250g", 8.50, 5.10, 9),
        ("Masala Chai Mix", 6.00, 3.20, 8),
        ("Cold Brew Bottle", 4.50, 2.40, 6),
        ("Orange Juice 1L", 3.80, 3.10, 5),
        ("Mineral Water 1L", 1.00, 1.08, 10),
    ],
    "Bakery": [
        ("Sourdough Loaf", 5.50, 2.30, 7),
        ("Butter Croissant", 2.80, 1.20, 9),
        ("Chocolate Cake", 18.00, 9.50, 2),
        ("Multigrain Bread", 3.20, 1.90, 6),
    ],
    "Snacks": [
        ("Salted Cashews 200g", 7.20, 5.60, 5),
        ("Dark Chocolate Bar", 3.50, 1.80, 7),
        ("Potato Chips", 1.80, 1.20, 10),
        ("Trail Mix", 5.40, 3.30, 4),
    ],
    "Household": [
        ("Dish Soap 500ml", 2.90, 2.05, 5),
        ("Paper Towels 4-pack", 4.80, 3.90, 4),
        ("Scented Candle", 12.00, 4.80, 2),
        ("Laundry Powder 1kg", 6.50, 6.80, 3),
    ],
    "Gifts": [
        ("Gift Hamper", 45.00, 28.00, 1),
        ("Ceramic Mug", 9.00, 3.50, 3),
        ("Tote Bag", 7.50, 3.00, 3),
    ],
}
BRANCHES = ["Main Street", "Station Road", "Online"]


def build(seed: int = 7) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    products = [(c, *p) for c, items in CATALOGUE.items() for p in items]
    popularity = np.array([p[4] for p in products], dtype=float)
    popularity /= popularity.sum()
    customers = [f"C{n:04d}" for n in range(1, 601)]
    # a few loyal customers visit far more often than the rest
    loyalty = rng.pareto(1.5, len(customers)) + 0.2
    loyalty /= loyalty.sum()

    rows, order_no = [], 1000
    days = pd.date_range("2024-12-01", "2026-11-30", freq="D")
    weekday_factor = [0.75, 0.70, 0.85, 0.95, 1.25, 1.55, 1.15]  # Mon..Sun
    for i, day in enumerate(days):
        season = 1.35 if day.month in (11, 12) else 1.0
        growth = 1 + 0.25 * i / len(days)
        for _ in range(rng.poisson(9 * weekday_factor[day.weekday()] * season * growth)):
            order_no += 1
            branch = rng.choice(BRANCHES, p=[0.5, 0.3, 0.2])
            customer = rng.choice(customers, p=loyalty) if rng.random() < 0.7 else ""
            lines = rng.choice(len(products), size=rng.integers(1, 5), replace=False, p=popularity)
            for idx in lines:
                category, name, price, cost, _pop = products[idx]
                rows.append(
                    {
                        "Invoice No": f"INV-{order_no}",
                        "Invoice Date": day.strftime("%Y-%m-%d"),
                        "Branch": branch,
                        "Category": category,
                        "Product": name,
                        "Quantity": int(rng.integers(1, 4)),
                        "Unit Price": price,
                        "Unit Cost": cost,
                        "Customer ID": customer,
                    }
                )
    return add_mistakes(pd.DataFrame(rows), rng)


def add_mistakes(df: pd.DataFrame, rng: np.random.Generator) -> pd.DataFrame:
    def pick(n: int) -> np.ndarray:
        return rng.choice(len(df), size=n, replace=False)

    messy = df.index[pick(250)]
    df.loc[messy, "Product"] = [
        f"  {p.upper()} " if i % 2 else p.lower().replace(" ", "  ")
        for i, p in enumerate(df.loc[messy, "Product"])
    ]
    df.loc[df.index[pick(25)], "Unit Price"] = np.nan
    df.loc[df.index[pick(40)], "Unit Cost"] = np.nan
    df.loc[df.index[pick(60)], "Category"] = ""
    df.loc[df.index[pick(10)], "Invoice Date"] = ""
    returns = df.index[pick(90)]
    df.loc[returns, "Quantity"] = -df.loc[returns, "Quantity"]
    duplicates = df.iloc[pick(80)]
    return pd.concat([df, duplicates]).sort_values("Invoice No", kind="stable")


if __name__ == "__main__":
    OUT.parent.mkdir(parents=True, exist_ok=True)
    data = build()
    data.to_csv(OUT, index=False)
    print(f"Wrote {len(data):,} rows to {OUT}")
