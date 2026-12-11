"""Write the cleaned dataset (a deliverable) without opening the dashboard.

Usage: python scripts/clean_data.py [export files...]
With no files, uses everything in data/raw, or the sample if that is empty.
"""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from sales_kpi import cleaning, metrics  # noqa: E402


def main(argv: list[str]) -> None:
    paths = [Path(a) for a in argv]
    if not paths:
        raw = ROOT / "data" / "raw"
        paths = sorted(p for p in raw.glob("*") if p.suffix.lower() in {".csv", ".xlsx", ".xlsm", ".xls"}
                       and not p.name.startswith("~$"))
    paths = paths or [ROOT / "data" / "sample" / "sales_export.csv"]

    result = cleaning.clean(
        [cleaning.read_export(p, p.name) for p in paths],
        cleaning.load_column_map(ROOT / "columns.toml"),
    )
    out = ROOT / "data" / "clean"
    out.mkdir(parents=True, exist_ok=True)
    result.data.to_csv(out / "sales_clean.csv", index=False, date_format="%Y-%m-%d")
    result.rejected.to_csv(out / "rows_left_out.csv", index=False, date_format="%Y-%m-%d")

    print(f"{result.rows_in:,} rows in, {len(result.data):,} used, {len(result.rejected):,} left out")
    for note in result.notes:
        print(" -", note)
    if len(result.data):
        k = metrics.kpis(result.data)
        profit = "n/a" if k["profit"] is None else f"{k['profit']:,.2f}"
        print(f"All dates: revenue {k['revenue']:,.2f}, profit {profit}, orders {k['orders']:,}")
    print(f"Saved to {out}")


if __name__ == "__main__":
    main(sys.argv[1:])
