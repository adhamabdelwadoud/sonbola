"""Loading + profiling of structured files. Pure pandas (no app imports) so the sandbox can reuse it."""
import re
import warnings
from pathlib import Path

import numpy as np
import pandas as pd

TABLE_EXT = {".csv", ".xlsx", ".xls"}
DOC_EXT = {".pdf", ".docx", ".txt", ".md"}
_DATE_RE = re.compile(r"^\s*\d{1,4}[-/.]\d{1,2}[-/.]\d{1,4}")


def safe_name(s: str) -> str:
    s = re.sub(r"\W+", "_", s, flags=re.UNICODE).strip("_")
    if not s or s[0].isdigit():
        s = "d_" + s
    return s


_TOTAL_RE = re.compile(r"grand\s*total|^\s*total\s*$|الاجمالي|الإجمالي|اجمالى|إجمالى|اجمالي|المجموع", re.I)


def _find_header(raw: pd.DataFrame) -> int:
    """Row index of the header: first of the top rows that is mostly filled with text."""
    top = raw.head(15)
    counts = top.notna().sum(axis=1)
    mx = counts.max() if len(counts) else 0
    for i in top.index:
        if mx and counts[i] >= max(2, 0.6 * mx):
            vals = [v for v in top.loc[i] if pd.notna(v)]
            if sum(isinstance(v, str) for v in vals) >= 0.6 * len(vals):
                return i
    return top.index[0] if len(top) else 0


def clean_raw(raw: pd.DataFrame) -> pd.DataFrame:
    """Headerless grid -> tidy table: detect header row, drop blank/total/unlabeled rows, fix types."""
    raw = raw.dropna(how="all").dropna(axis=1, how="all")
    if raw.empty:
        return raw
    h = _find_header(raw)
    names, seen = [], {}
    for j, v in enumerate(raw.loc[h]):
        n = str(v).strip() if pd.notna(v) else f"col{j + 1}"
        seen[n] = seen.get(n, 0) + 1
        names.append(n if seen[n] == 1 else f"{n}_{seen[n]}")
    df = raw.loc[raw.index > h].copy()
    df.columns = names
    df = df.dropna(how="all")
    for c in df.columns:  # strip strings, trailing tabs/spaces
        df[c] = df[c].map(lambda v: v.strip() if isinstance(v, str) else v)
    # drop "Grand Total"/"الإجمالي" rows
    is_total = df.apply(lambda r: any(isinstance(v, str) and _TOTAL_RE.search(v) for v in r), axis=1)
    df = df[~is_total]
    # drop unlabeled rows (stray subtotals): label column = most-filled text column
    txt = [c for c in df.columns if df[c].map(lambda v: isinstance(v, str)).mean() > 0.5]
    if txt:
        label = max(txt, key=lambda c: df[c].notna().mean())
        df = df[df[label].notna()]
    df = df.infer_objects()
    for c in df.columns:  # numeric-looking object columns -> numbers
        if df[c].dtype == object:
            num = pd.to_numeric(df[c], errors="coerce")
            if df[c].notna().sum() and num.notna().sum() >= 0.9 * df[c].notna().sum():
                df[c] = num
    return df.reset_index(drop=True)


def read_tables(path: str | Path, sheet: str | None = None) -> list[tuple[str, pd.DataFrame]]:
    """Return [(sheet_name, df)] for a csv/xlsx/xls file. Messy layouts (blank rows on top, totals) are cleaned."""
    path = Path(path)
    ext = path.suffix.lower()
    if ext == ".csv":
        df = None
        for enc in ("utf-8-sig", "cp1256", "latin-1"):
            try:
                df = pd.read_csv(path, encoding=enc)
                if df.shape[1] == 1:  # maybe ; or tab separated
                    df2 = pd.read_csv(path, encoding=enc, sep=None, engine="python")
                    df = df2 if df2.shape[1] > 1 else df
                if sum(str(c).startswith("Unnamed") for c in df.columns) > df.shape[1] / 2:
                    df = clean_raw(pd.read_csv(path, encoding=enc, header=None))
                break
            except UnicodeDecodeError:
                continue
        if df is None:
            raise ValueError("Cannot decode CSV")
        return [("", df)]
    cache = path.with_name(path.name + ".cache.pkl")  # cleaned sheets, written by us (big workbooks parse slowly)
    allsheets = None
    if cache.exists() and cache.stat().st_mtime >= path.stat().st_mtime:
        try:
            allsheets = pd.read_pickle(cache)
        except Exception:
            allsheets = None
    if allsheets is None:
        out = []
        for sh, raw in pd.read_excel(path, sheet_name=None, header=None).items():
            df = clean_raw(raw)
            if len(df) >= 2 and df.shape[1] >= 2:
                out.append((str(sh).strip(), df))
        allsheets = out
        try:
            pd.to_pickle(allsheets, cache)
        except OSError:
            pass
    return [(sh, df) for sh, df in allsheets if sheet is None or sh == sheet]


def prepare(df: pd.DataFrame) -> pd.DataFrame:
    """Clean column names and parse date-like text columns."""
    df = df.copy()
    df.columns = [str(c).strip() for c in df.columns]
    df = df.dropna(how="all").dropna(axis=1, how="all")
    for c in df.columns:
        s = df[c]
        if pd.api.types.is_string_dtype(s) or s.dtype == object:
            sample = s.dropna().astype(str).head(30)
            if len(sample) and sample.map(lambda v: bool(_DATE_RE.match(v))).mean() > 0.8:
                with warnings.catch_warnings():
                    warnings.simplefilter("ignore")
                    parsed = pd.to_datetime(s, errors="coerce", format="mixed")
                if parsed.notna().mean() > 0.8:
                    df[c] = parsed
    return df


def load_dataset(path: str | Path, sheet: str | None = None) -> pd.DataFrame:
    tabs = read_tables(path, sheet)
    if not tabs:
        raise ValueError("Empty file")
    return prepare(tabs[0][1])


_ID_RE = re.compile(r"(^|[_\s])(id|code|no|num|number|index)($|[_\s])|رقم|كود|معرف|^م$", re.I)
_TIME_PARTS = re.compile(r"^(year|month|day|week|سنة|شهر|يوم|أسبوع|اسبوع)$", re.I)


def is_id_like(name: str, s: pd.Series) -> bool:
    if _ID_RE.search(name) or _TIME_PARTS.match(name):
        return True
    return bool(pd.api.types.is_integer_dtype(s) and s.nunique() == len(s) and len(s) > 20)


def col_kind(s: pd.Series) -> str:
    if pd.api.types.is_datetime64_any_dtype(s):
        return "date"
    if pd.api.types.is_bool_dtype(s):
        return "category"
    if pd.api.types.is_numeric_dtype(s):
        return "numeric"
    n = s.nunique(dropna=True)
    if 2 <= n <= max(50, int(0.2 * len(s))):
        return "category"
    return "text"


def _py(v):
    if isinstance(v, (np.integer,)):
        return int(v)
    if isinstance(v, (np.floating,)):
        return None if np.isnan(v) else float(v)
    if isinstance(v, pd.Timestamp):
        return v.date().isoformat()
    return v


def profile(df: pd.DataFrame, name: str = "") -> dict:
    df = prepare(df) if not any(pd.api.types.is_datetime64_any_dtype(df[c]) for c in df.columns) else df
    cols = []
    date_col = None
    for c in df.columns:
        k = col_kind(df[c])
        if k == "date" and date_col is None:
            date_col = c
        cols.append({
            "name": c, "dtype": str(df[c].dtype), "kind": k,
            "missing": int(df[c].isna().sum()), "unique": int(df[c].nunique(dropna=True)),
        })
    date_range = None
    if date_col is not None:
        d = df[date_col].dropna()
        if len(d):
            date_range = [d.min().date().isoformat(), d.max().date().isoformat()]
    total = max(df.shape[0] * df.shape[1], 1)
    return {
        "name": name, "rows": int(df.shape[0]), "cols": int(df.shape[1]), "columns": cols,
        "date_col": date_col, "date_range": date_range,
        "missing_pct": round(100 * int(df.isna().sum().sum()) / total, 2),
        "duplicates": int(df.duplicated().sum()),
    }


def describe_text(df: pd.DataFrame, name: str) -> str:
    """Compact text description for the LLM."""
    p = profile(df, name)
    lines = [f"Dataset `{name}`: {p['rows']} rows x {p['cols']} cols; date column: {p['date_col']}; range: {p['date_range']}; "
             f"missing {p['missing_pct']}%; duplicate rows {p['duplicates']}"]
    for c in p["columns"]:
        extra = ""
        s = df[c["name"]]
        if c["kind"] == "numeric":
            extra = f" min={_py(s.min())} max={_py(s.max())} mean={round(float(s.mean()), 2) if s.notna().any() else None}"
        elif c["kind"] == "category":
            extra = " values=" + ", ".join(map(str, s.dropna().unique()[:8]))
        lines.append(f"- {c['name']} ({c['kind']}, {c['dtype']}, missing={c['missing']}){extra}")
    lines.append("Sample rows:\n" + df.head(5).to_string(max_colwidth=24))
    return "\n".join(lines)
