"""Agent tools: list_datasets, describe_dataset, run_python, search_documents, make_chart."""
import asyncio
import json
import re

import pandas as pd

from . import charts, db, rag
from .datasets import describe_text, load_dataset
from .sandbox import run_code

TOOLS = [
    {"name": "list_datasets", "description": "List the structured datasets (tables) and documents available in the current department.",
     "parameters": {"type": "object", "properties": {}}},
    {"name": "describe_dataset", "description": "Columns, types, ranges, missing values and sample rows of one dataset.",
     "parameters": {"type": "object", "properties": {"name": {"type": "string"}}, "required": ["name"]}},
    {"name": "run_python",
     "description": ("Execute Python (pandas, numpy, duckdb, plotly) against the datasets to compute any number. "
                     "Every dataset is a pandas DataFrame variable AND in dict `dfs`; `df` = first dataset; `sql('SELECT ...')` runs DuckDB SQL over datasets by name. "
                     "Assign the final answer (DataFrame or value) to `result`; use print() for extras; build Plotly figures with px/go and assign to `fig`. "
                     "No file or network access."),
     "parameters": {"type": "object", "properties": {"code": {"type": "string"}, "purpose": {"type": "string", "description": "One short sentence: what this calculates"}}, "required": ["code"]}},
    {"name": "search_documents", "description": "Search the department's uploaded documents (PDF/Word/text) and get cited passages.",
     "parameters": {"type": "object", "properties": {"query": {"type": "string"}}, "required": ["query"]}},
    {"name": "make_chart", "description": "Quickly draw a bar, line or pie chart from a dataset (aggregated).",
     "parameters": {"type": "object", "properties": {
         "dataset": {"type": "string"}, "kind": {"type": "string", "enum": ["bar", "line", "pie"]},
         "x": {"type": "string", "description": "category or date column"}, "y": {"type": "string", "description": "numeric column (omit for counts)"},
         "agg": {"type": "string", "enum": ["sum", "mean", "count"]}, "title": {"type": "string"}, "top_n": {"type": "integer"}},
         "required": ["dataset", "kind", "x"]}},
]


def datasets_for(dept: str) -> list[dict]:
    """[{name, path, sheet, file, profile}] from the files table."""
    out = []
    for r in db.query("SELECT * FROM files WHERE department=? AND kind='table' ORDER BY id", (dept,)):
        meta = json.loads(r["meta"] or "{}")
        path = db.ensure_local(r) if meta.get("datasets") else r["stored_path"]  # restore from the DB after a disk wipe
        for d in meta.get("datasets", []):
            out.append({"name": d["name"], "sheet": d.get("sheet", ""), "path": path, "file": r["name"], "profile": d["profile"]})
    return out


def docs_for(dept: str) -> list[dict]:
    return db.query("SELECT id,name FROM files WHERE department=? AND kind='doc'", (dept,))


def schema_summary(dept: str) -> str:
    ds, docs = datasets_for(dept), docs_for(dept)
    if not ds and not docs:
        return "No files uploaded yet for this department. Ask the user to upload files (📎)."
    lines = []
    seen_files = set()
    for d in ds:
        p = d["profile"]
        first = d["file"] not in seen_files
        seen_files.add(d["file"])
        if first or len(ds) <= 3:  # main/first table: full columns
            cols = ", ".join(f"{c['name']}[{c['kind'][0]}]" for c in p["columns"][:40]) + (" ..." if len(p["columns"]) > 40 else "")
            lines.append(f"- `{d['name']}`{' [MAIN TABLE]' if first else ''}: {p['rows']} rows; dates {p['date_range']}; columns: {cols}")
            totals = [c["name"] for c in p["columns"] if re.search(r"اجمال|إجمال|total|sum|مجموع", c["name"], re.I) and c["kind"] == "numeric"]
            if totals:
                lines.append(f"  WARNING pre-computed TOTAL columns: {', '.join(totals)}. NEVER add them to the per-period columns (double counting); use them only to cross-check.")
        else:  # other sheets: name + size only (call describe_dataset for details) - keeps the prompt small and fast
            lines.append(f"- `{d['name']}`: {p['rows']} rows x {p['cols']} cols (use describe_dataset)")
    for d in docs:
        lines.append(f"- DOCUMENT: {d['name']} (use search_documents)")
    return "\n".join(lines)


def _json_ok(x) -> str:
    return json.dumps(x, ensure_ascii=False, default=str)


async def call_tool(name: str, args: dict, dept: str) -> tuple[str, list[dict]]:
    """Returns (text for the LLM, UI blocks)."""
    ds = datasets_for(dept)
    try:
        if name == "list_datasets":
            return _json_ok({"datasets": [{"name": d["name"], "rows": d["profile"]["rows"], "columns": [c["name"] for c in d["profile"]["columns"]]} for d in ds],
                             "documents": [d["name"] for d in docs_for(dept)]}), []
        if name == "describe_dataset":
            d = next((x for x in ds if x["name"] == args.get("name")), None)
            if not d:
                return f"Unknown dataset. Available: {[x['name'] for x in ds]}", []
            df = await asyncio.to_thread(load_dataset, d["path"], d["sheet"] or None)
            return describe_text(df, d["name"]), []
        if name == "run_python":
            code = args.get("code", "")
            res = await asyncio.to_thread(run_code, code, [{"name": d["name"], "path": d["path"], "sheet": d["sheet"]} for d in ds])
            blocks = [{"type": "code", "title": args.get("purpose") or "", "code": code,
                       "output": (res["stdout"] + ("\n" + res["result_text"] if res["result_text"] else "")).strip()[:3000], "error": res["error"]}]
            if res["table"] and len(res["table"]["rows"]) > 1:
                blocks.append({"type": "table", **res["table"]})
            for f in res["figures"]:
                blocks.append({"type": "chart", "title": (f.get("layout", {}).get("title") or {}).get("text", "") if isinstance(f.get("layout", {}).get("title"), dict) else "", "figure": f})
            text = f"stdout:\n{res['stdout']}\nresult:\n{res['result_text']}"
            if res["figures"]:
                text += f"\n[{len(res['figures'])} chart(s) were created and shown to the user]"
            if res["error"]:
                text = f"ERROR: {res['error']}\n" + text + "\nFix the code and try again."
            return text[:6000], blocks
        if name == "search_documents":
            hits = await asyncio.to_thread(rag.search, dept, args.get("query", ""), 5)
            if not hits:
                return "No relevant passages found in the uploaded documents.", []
            text = "\n\n".join(f"[{h['file_name']} p.{h['page']}] {h['text']}" for h in hits)
            return text, [{"type": "sources", "items": [{"file": h["file_name"], "page": h["page"], "snippet": h["text"][:220]} for h in hits]}]
        if name == "make_chart":
            d = next((x for x in ds if x["name"] == args.get("dataset")), None)
            if not d:
                return f"Unknown dataset. Available: {[x['name'] for x in ds]}", []
            df = await asyncio.to_thread(load_dataset, d["path"], d["sheet"] or None)
            x, y, agg = args["x"], args.get("y"), args.get("agg") or ("sum" if args.get("y") else "count")
            if x not in df.columns:
                return f"Column '{x}' not found. Columns: {list(df.columns)}", []
            key = df[x]
            if pd.api.types.is_datetime64_any_dtype(key):
                key = key.dt.to_period("M").dt.to_timestamp()
            g = (df.groupby(key).size() if agg == "count" or not y else df.groupby(key)[y].agg(agg))
            if not pd.api.types.is_datetime64_any_dtype(key):
                g = g.sort_values(ascending=False)
            g = g.head(args.get("top_n") or 15)
            labels = [str(i.date()) if hasattr(i, "date") else str(i) for i in g.index]
            vals = [round(float(v), 2) for v in g.values]
            title = args.get("title") or f"{agg} {y or ''} / {x}"
            kind = args.get("kind", "bar")
            blk = charts.line(title, labels, vals) if kind == "line" else charts.pie(title, labels, vals) if kind == "pie" else charts.bar(title, labels, vals, horizontal=False)
            return f"Chart created: {title}. Data: " + _json_ok(dict(zip(labels, vals))), [blk]
    except Exception as e:  # noqa: BLE001
        return f"Tool error: {type(e).__name__}: {e}", []
    return f"Unknown tool {name}", []
