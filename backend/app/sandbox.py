"""Restricted Python execution for the agent's numeric answers.

Layers: (1) static AST check here, (2) stripped builtins + import whitelist + no sockets + DuckDB with
external access off inside the child process, (3) temp working dir, (4) wall-clock timeout.
This is a best-effort sandbox; docker-compose adds container isolation on top.
"""
import ast
import json
import subprocess
import sys
import tempfile
from pathlib import Path

TIMEOUT_S = 30
BACKEND_DIR = str(Path(__file__).resolve().parents[1])
ALLOWED_IMPORTS = {"pandas", "numpy", "duckdb", "plotly", "math", "statistics", "datetime", "json", "re",
                   "collections", "itertools", "functools"}
BLOCKED_NAMES = {"open", "exec", "eval", "compile", "input", "breakpoint", "__import__", "globals", "locals",
                 "vars", "getattr", "setattr", "delattr", "memoryview", "help", "exit", "quit"}
BLOCKED_ATTRS = {
    "os", "sys", "subprocess", "importlib", "builtins", "system", "popen", "spawn", "fork", "socket",
    "read_csv", "read_excel", "read_parquet", "read_json", "read_pickle", "read_sql", "read_sql_query",
    "read_sql_table", "read_html", "read_table", "read_feather", "read_clipboard", "read_hdf", "read_xml",
    "read_fwf", "read_orc", "read_stata", "read_sas", "read_spss", "read_gbq", "read_csv_auto",
    "to_csv", "to_excel", "to_parquet", "to_pickle", "to_sql", "to_feather", "to_clipboard", "to_hdf",
    "to_xml", "to_stata", "to_orc", "to_latex", "write_html", "write_image", "write_json", "write",
    "load", "loadtxt", "genfromtxt", "fromfile", "tofile", "save", "savez", "savetxt", "memmap", "DataSource",
    "from_file", "ExcelWriter", "HDFStore",
}


class SandboxError(Exception):
    pass


def validate(code: str) -> None:
    try:
        tree = ast.parse(code)
    except SyntaxError as e:
        raise SandboxError(f"SyntaxError: {e}") from e
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for a in node.names:
                if a.name.split(".")[0] not in ALLOWED_IMPORTS:
                    raise SandboxError(f"Import '{a.name}' is not allowed. Allowed: {sorted(ALLOWED_IMPORTS)}")
        elif isinstance(node, ast.ImportFrom):
            if (node.module or "").split(".")[0] not in ALLOWED_IMPORTS or node.level:
                raise SandboxError(f"Import from '{node.module}' is not allowed. Allowed: {sorted(ALLOWED_IMPORTS)}")
        elif isinstance(node, ast.Name) and node.id in BLOCKED_NAMES:
            raise SandboxError(f"Use of '{node.id}' is not allowed")
        elif isinstance(node, ast.Attribute):
            if node.attr.startswith("__") or node.attr in BLOCKED_ATTRS:
                raise SandboxError(f"Access to attribute '{node.attr}' is not allowed")


def run_code(code: str, datasets: list[dict], timeout: int = TIMEOUT_S) -> dict:
    """datasets: [{name, path, sheet}]. Returns {stdout,error,result_text,table,figures}."""
    try:
        validate(code)
    except SandboxError as e:
        return {"stdout": "", "error": str(e), "result_text": "", "table": None, "figures": []}
    with tempfile.TemporaryDirectory(prefix="sanbula_") as tmp:
        payload = json.dumps({"code": code, "datasets": datasets, "workdir": tmp, "backend_dir": BACKEND_DIR,
                              # library folders of this process: on serverless hosts (Vercel) they come from PYTHONPATH, which -I ignores
                              "paths": [p for p in sys.path if p and Path(p).is_dir()]})
        try:
            p = subprocess.run(
                [sys.executable, "-I", str(Path(__file__).with_name("sandbox_runner.py"))],
                input=payload, capture_output=True, text=True, encoding="utf-8", timeout=timeout, cwd=tmp,
                env={"PATH": "", "SYSTEMROOT": __import__("os").environ.get("SYSTEMROOT", "")},
            )
        except subprocess.TimeoutExpired:
            return {"stdout": "", "error": f"Timeout: code ran longer than {timeout}s", "result_text": "", "table": None, "figures": []}
    marker = "\n__SANBULA_RESULT__"
    if marker not in p.stdout:
        return {"stdout": "", "error": (p.stderr or "Sandbox crashed")[-1500:], "result_text": "", "table": None, "figures": []}
    return json.loads(p.stdout.split(marker, 1)[1])
