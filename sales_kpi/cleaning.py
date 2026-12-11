"""Turn a billing-app export into one clean table, and say what was changed.

Every rule here is written in plain language in docs/KPI_DEFINITIONS.md.
Change them together.
"""

import hashlib
import io
import re
import tomllib
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd

# our column name -> headings seen in exports (compared without case, spaces or punctuation)
ALIASES = {
    "order_id": ["order id", "invoice no", "invoice number", "invoice id", "invoice", "bill no", "receipt no"],
    "order_date": ["order date", "invoice date", "date", "bill date"],
    "product": ["product", "product name", "item", "item name", "description"],
    "category": ["category", "product category", "department"],
    "branch": ["branch", "store", "outlet", "location", "region", "country"],
    "quantity": ["quantity", "qty", "units"],
    "unit_price": ["unit price", "price", "rate", "selling price"],
    "unit_cost": ["unit cost", "cost price", "purchase price"],
    "revenue": ["sales", "revenue", "line total", "net amount"],
    "profit": ["profit"],
    "customer": ["customer id", "customer", "customer code", "customer name"],
}
REQUIRED = ["order_id", "order_date", "product"]
CLEAN_COLUMNS = [
    "order_id", "order_date", "branch", "category", "product",
    "quantity", "revenue", "profit", "customer_id",
]


@dataclass
class CleanResult:
    data: pd.DataFrame       # one row per sold (or returned) line
    rejected: pd.DataFrame   # rows left out, with a reason
    notes: list[str]         # fixes applied, in plain language
    rows_in: int


def _key(text: str) -> str:
    return re.sub(r"[^a-z0-9]", "", str(text).lower())


def read_export(source, name: str) -> pd.DataFrame:
    """Read one CSV or Excel export. `source` is a path or the file's bytes."""
    if isinstance(source, bytes):
        source = io.BytesIO(source)
    if name.lower().endswith((".xlsx", ".xlsm", ".xls")):
        return pd.read_excel(source, dtype=object)
    try:
        return pd.read_csv(source, dtype=str, encoding="utf-8-sig")
    except UnicodeDecodeError:
        if hasattr(source, "seek"):
            source.seek(0)
        return pd.read_csv(source, dtype=str, encoding="cp1252")


def load_column_map(path: Path) -> dict[str, str]:
    """Optional columns.toml: our name = "heading in the client's file"."""
    if not path.exists():
        return {}
    return tomllib.loads(path.read_text(encoding="utf-8-sig")).get("columns", {})


def map_columns(raw: pd.DataFrame, column_map: dict[str, str] | None = None) -> pd.DataFrame:
    """Rename the export's headings to ours. Unrecognised columns are dropped,
    which keeps names, phone numbers and addresses out of the dashboard."""
    headings = {_key(c): c for c in raw.columns}
    found = {}
    for ours, aliases in ALIASES.items():
        wanted = [column_map[ours]] if column_map and ours in column_map else [ours, *aliases]
        for alias in wanted:
            if _key(alias) in headings:
                found[ours] = headings[_key(alias)]
                break

    missing = [c for c in REQUIRED if c not in found]
    if "revenue" not in found and "unit_price" not in found:
        missing.append("revenue or unit_price")
    if missing:
        raise ValueError(
            f"Could not find these columns: {', '.join(missing)}. "
            f"The file has: {', '.join(map(str, raw.columns))}. "
            "Add the matching headings to columns.toml (see docs/USER_GUIDE.md)."
        )
    return pd.DataFrame({ours: raw[theirs] for ours, theirs in found.items()}).reset_index(drop=True)


def _text(series: pd.Series) -> pd.Series:
    """Trim and collapse spaces; empty cells become <NA>."""
    out = series.astype("string").str.strip().str.replace(r"\s+", " ", regex=True)
    return out.mask(out == "")


def _number(series: pd.Series) -> pd.Series:
    if pd.api.types.is_numeric_dtype(series):
        return series.astype(float)
    text = series.astype("string").str.strip()
    text = text.str.replace(r"^\((.*)\)$", r"-\1", regex=True)  # (12.50) means -12.50
    text = text.str.replace(r"[^0-9.\-]", "", regex=True)
    return pd.to_numeric(text, errors="coerce").astype(float)


def parse_dates(series: pd.Series, day_first: bool = True) -> pd.Series:
    """Parse dates. Year-first is unambiguous. For 03/04/2026 style, the file
    itself decides if any value can only be read one way, else `day_first`."""
    if pd.api.types.is_datetime64_any_dtype(series):
        return series.dt.normalize()
    text = series.astype("string").str.strip().str.split(r"[ T]", n=1, regex=True).str[0]
    out = pd.to_datetime(text, format="%Y-%m-%d", errors="coerce")

    parts = text.str.extract(r"^(\d{1,2})[/.\-](\d{1,2})[/.\-](\d{2}|\d{4})$")
    slashed = parts[0].notna()
    if slashed.any():
        first, second = parts[0][slashed].astype(int), parts[1][slashed].astype(int)
        if (first > 12).any():
            day_first = True
        elif (second > 12).any():
            day_first = False
        year = parts[2][slashed].astype(int)
        year = year.where(year >= 100, year + 2000)
        out.loc[slashed] = pd.to_datetime(
            pd.DataFrame(
                {"year": year, "month": second if day_first else first, "day": first if day_first else second}
            ),
            errors="coerce",
        )

    rest = out.isna() & text.notna() & ~slashed
    if rest.any():  # e.g. 05-Mar-2026
        out.loc[rest] = pd.to_datetime(text[rest], format="mixed", dayfirst=day_first, errors="coerce")
    return out


def _most_common(frame: pd.DataFrame, key: str, value: str) -> pd.Series:
    """For each `key`, the most frequent non-empty `value`."""
    counts = frame.dropna(subset=[value]).groupby([key, value], sort=True).size()
    if counts.empty:
        return pd.Series(dtype=object)
    best = counts.sort_values(ascending=False, kind="stable").reset_index()
    return best.drop_duplicates(key).set_index(key)[value]


def clean(raw_files: list[pd.DataFrame], column_map: dict[str, str] | None = None,
          day_first: bool = True) -> CleanResult:
    """Clean one or more raw exports and combine them."""
    frames = []
    for number, raw in enumerate(raw_files):
        frame = map_columns(raw, column_map)
        frame["order_date"] = parse_dates(frame["order_date"], day_first)
        frame["_file"] = number
        frames.append(frame)
    df = pd.concat(frames, ignore_index=True)
    for column in ALIASES:
        if column not in df:
            df[column] = np.nan
    rows_in = len(df)
    notes: list[str] = []

    for column in ["order_id", "product", "category", "branch", "customer"]:
        df[column] = _text(df[column])
    for column in ["quantity", "unit_price", "unit_cost", "revenue", "profit"]:
        df[column] = _number(df[column])
    if all("quantity" not in map_columns(r, column_map) for r in raw_files):
        df["quantity"] = 1.0
        notes.append("No quantity column: each line counted as 1 unit.")

    # same product typed differently -> most common spelling
    product_key = df["product"].str.casefold()
    spelling = _most_common(df.assign(_k=product_key), "_k", "product")
    standard = product_key.map(spelling).astype("string")
    renamed = int((df["product"].notna() & (df["product"] != standard)).sum())
    if renamed:
        notes.append(f"Product names tidied to one spelling on {renamed:,} rows.")
    df["product"] = standard

    df["revenue"] = df["revenue"].fillna(df["quantity"] * df["unit_price"])

    # reasons to leave a row out; the first that applies is reported
    # Rows repeated *within* a file are duplicates. The same row in two files
    # (overlapping monthly exports) is caught as well.
    same = ["order_id", "order_date", "branch", "product", "quantity", "revenue", "customer"]
    checks = [
        ("No invoice number", df["order_id"].isna()),
        ("No product name", df["product"].isna()),
        ("Missing or unreadable date", df["order_date"].isna()),
        ("Missing or zero quantity", df["quantity"].isna() | (df["quantity"] == 0)),
        ("Missing price", df["revenue"].isna()),
        ("Duplicate line", df.duplicated(subset=same, keep="first")),
    ]
    reason = pd.Series(pd.NA, index=df.index, dtype="string")
    for label, failed in checks:
        reason = reason.mask(reason.isna() & failed, label)
    rejected = df[reason.notna()].drop(columns="_file")
    rejected.insert(0, "reason", reason[reason.notna()])
    df = df[reason.isna()].copy()

    blank = df["category"].isna()
    if blank.any():
        known = df["product"].map(_most_common(df, "product", "category"))
        df.loc[blank, "category"] = known[blank]
        notes.append(f"Category filled in from the product on {int(blank.sum()):,} rows.")
    df["category"] = df["category"].fillna("Uncategorised")
    df["branch"] = df["branch"].fillna("Main")

    # profit: given by the export, else revenue minus quantity x cost
    no_cost = df["profit"].isna() & df["unit_cost"].isna()
    typical_cost = df["product"].map(df.groupby("product")["unit_cost"].median())
    filled = int((no_cost & typical_cost.notna()).sum())
    df["unit_cost"] = df["unit_cost"].fillna(typical_cost.astype(float))
    if filled:
        notes.append(f"Missing cost filled with the product's usual cost on {filled:,} rows.")
    df["profit"] = df["profit"].fillna(df["revenue"] - df["quantity"] * df["unit_cost"])
    unknown = int(df["profit"].isna().sum())
    if unknown:
        notes.append(f"{unknown:,} rows have no cost, so they count in revenue but not in profit.")

    returns = int((df["quantity"] < 0).sum())
    if returns:
        notes.append(f"{returns:,} return lines (negative quantity) are subtracted from revenue and profit.")

    # customer names never reach the dashboard: replace each with a short code
    names = df["customer"].dropna()
    if names.str.contains(" ", regex=False).any():
        codes = {n: "C-" + hashlib.sha256(n.casefold().encode()).hexdigest()[:8] for n in names.unique()}
        df["customer"] = df["customer"].map(codes).astype("string")
        rejected = rejected.assign(customer=rejected["customer"].map(codes).astype("string"))
        notes.append("Customer names replaced with codes.")
    df["customer_id"] = df["customer"]

    df = df[CLEAN_COLUMNS].sort_values(["order_date", "order_id"], kind="stable").reset_index(drop=True)
    return CleanResult(df, rejected.reset_index(drop=True), notes, rows_in)
