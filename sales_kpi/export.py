"""Excel downloads."""

import io

import pandas as pd


def _safe(value):
    # stop text from a client's file being run as a formula when opened in Excel
    if isinstance(value, str) and value.startswith(("=", "+", "-", "@", "\t", "\r")):
        return "'" + value
    return value


def to_excel(df: pd.DataFrame, sheet: str = "Data") -> bytes:
    out = df.copy()
    for column in out.columns:
        if not (pd.api.types.is_numeric_dtype(out[column]) or pd.api.types.is_datetime64_any_dtype(out[column])):
            out[column] = out[column].astype(object).where(out[column].notna(), None).map(_safe)
    buffer = io.BytesIO()
    with pd.ExcelWriter(buffer, engine="openpyxl", date_format="yyyy-mm-dd",
                        datetime_format="yyyy-mm-dd") as writer:
        out.to_excel(writer, index=False, sheet_name=sheet[:31])
        worksheet = writer.sheets[sheet[:31]]
        worksheet.freeze_panes = "A2"
        for cells in worksheet.columns:
            width = max(len(str(c.value if c.value is not None else "")) for c in cells[:200])
            worksheet.column_dimensions[cells[0].column_letter].width = min(max(width + 2, 11), 45)
    return buffer.getvalue()
