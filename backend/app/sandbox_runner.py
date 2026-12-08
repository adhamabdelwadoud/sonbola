"""Runs INSIDE the sandbox subprocess (python -I). Reads JSON from stdin, executes the code, prints JSON.

Restrictions (defense in depth, see sandbox.py for the static AST check):
 - builtins stripped (no open/exec/eval/compile/input), `import` limited to a whitelist
 - sockets disabled, DuckDB external file access disabled
 - cwd is a throw-away temp dir; memory limit on POSIX; parent enforces a wall-clock timeout
"""
import builtins
import contextlib
import io
import json
import os
import socket
import sys
import types

payload = json.loads(sys.stdin.read())
sys.path.insert(0, payload["backend_dir"])
sys.path.extend(p for p in payload.get("paths", []) if p not in sys.path)

# ---- network off
def _no_net(*a, **k):
    raise PermissionError("Network access is disabled in the sandbox")

socket.socket.connect = _no_net
socket.socket.connect_ex = _no_net
socket.create_connection = _no_net
socket.getaddrinfo = _no_net

try:  # POSIX memory cap
    import resource
    resource.setrlimit(resource.RLIMIT_AS, (3 * 1024 ** 3, 3 * 1024 ** 3))
except Exception:
    pass

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import duckdb as _duckdb  # noqa: E402
import plotly.express as px  # noqa: E402
import plotly.graph_objects as go  # noqa: E402
import plotly.io as pio  # noqa: E402

from app.datasets import prepare, read_tables  # noqa: E402

# print floats in full (never 1.356140e+06): the model copies numbers from this text
pd.set_option("display.float_format", lambda v: f"{v:.2f}")
pd.set_option("display.width", 250)
pd.set_option("display.max_columns", 40)
np.set_printoptions(suppress=True)

pio.templates["alwafra"] = go.layout.Template(layout=dict(
    colorway=["#F0583C", "#36383A", "#F6806A", "#8E9193", "#B03520", "#FBA999", "#6B6E70"],
    font=dict(family="IBM Plex Sans Arabic, Cairo, sans-serif", color="#36383A"),
    paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
))
pio.templates.default = "alwafra"

dfs = {}
_cache = {}
for d in payload["datasets"]:
    if d["path"] not in _cache:  # read each workbook once (not once per sheet)
        _cache[d["path"]] = {sh: prepare(t) for sh, t in read_tables(d["path"])}
    dfs[d["name"]] = _cache[d["path"]][d.get("sheet") or ""]

# ---- DuckDB with external access disabled; every dataset is a view
_con = _duckdb.connect(":memory:", config={"enable_external_access": False})
for n, df in dfs.items():
    _con.register(n, df)


def sql(query: str):
    """Run a SQL query over the datasets and return a DataFrame."""
    return _con.sql(query).df()


_duck = types.SimpleNamespace(sql=lambda q, **k: sql(q), query=lambda q, **k: sql(q),
                              connect=lambda *a, **k: _con, execute=lambda q, *a: _con.execute(q, *a))

ALLOWED = {
    "pandas": pd, "numpy": np, "duckdb": _duck, "plotly": types.SimpleNamespace(express=px, graph_objects=go, io=pio),
    "plotly.express": px, "plotly.graph_objects": go,
    "math": __import__("math"), "statistics": __import__("statistics"), "datetime": __import__("datetime"),
    "json": __import__("json"), "re": __import__("re"), "collections": __import__("collections"),
    "itertools": __import__("itertools"), "functools": __import__("functools"),
}


def safe_import(name, globals=None, locals=None, fromlist=(), level=0):
    if name in ALLOWED:
        if "." in name and not fromlist:  # `import plotly.express as px` -> top-level namespace
            return ALLOWED[name.split(".")[0]]
        return ALLOWED[name]
    raise ImportError(f"Import of '{name}' is not allowed in the sandbox")


BLOCKED = {"open", "exec", "eval", "compile", "input", "breakpoint", "__import__", "globals", "locals",
           "vars", "getattr", "setattr", "delattr", "memoryview", "help", "exit", "quit"}
safe_builtins = {k: v for k, v in vars(builtins).items() if k not in BLOCKED}
safe_builtins["__import__"] = safe_import

figures: list = []
g = {"__builtins__": safe_builtins, "__name__": "sandbox", "pd": pd, "np": np, "px": px, "go": go,
     "duckdb": _duck, "sql": sql, "dfs": dfs, "figures": figures, "result": None}
g.update(dfs)
if dfs:
    g["df"] = next(iter(dfs.values()))

out = io.StringIO()
error = None
os.chdir(payload["workdir"])
try:
    with contextlib.redirect_stdout(out):
        exec(compile(payload["code"], "<sandbox>", "exec"), g)
except BaseException as e:  # noqa: BLE001
    error = f"{type(e).__name__}: {e}"

res = {"stdout": out.getvalue()[:8000], "error": error, "result_text": "", "table": None, "figures": []}


def _is_fig(o):
    return isinstance(o, go.Figure)


try:
    r = g.get("result")
    if isinstance(r, pd.Series):
        r = r.reset_index() if r.name is not None or r.index.name else r.to_frame()
    if isinstance(r, pd.DataFrame):
        r = r.head(200)
        res["result_text"] = r.head(40).to_string(max_colwidth=40)[:5000]
        if not isinstance(r.index, pd.RangeIndex) or r.index.name is not None:  # groupby result: keep the labels as a column
            r = r.reset_index()
        if isinstance(r.columns, pd.MultiIndex):
            r.columns = [" ".join(str(x) for x in c if str(x)) for c in r.columns]
        j = json.loads(r.to_json(orient="split", date_format="iso", default_handler=str))
        if not any(isinstance(v, (list, dict)) for row in j["data"] for v in row):  # nested cells = broken result, show no table
            res["table"] = {"columns": [str(c) for c in j["columns"]], "rows": j["data"]}
    elif r is not None:
        res["result_text"] = str(r)[:5000]
    figs = [f for f in figures if _is_fig(f)]
    for k in ("fig", "fig1", "fig2"):
        if _is_fig(g.get(k)) and not any(g[k] is f for f in figs):
            figs.append(g[k])
    res["figures"] = [json.loads(f.to_json()) for f in figs[:4]]
except BaseException as e:  # noqa: BLE001
    res["error"] = (res["error"] or "") + f" [result serialization: {e}]"

sys.stdout.write("\n__SANBULA_RESULT__" + json.dumps(res, default=str))
