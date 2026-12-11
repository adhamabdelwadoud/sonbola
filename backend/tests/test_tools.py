import pandas as pd
import pytest

from app import insights, rag
from app.config import load_departments_config, normalize_department

DEPARTMENTS = {d["id"]: normalize_department(d) for d in load_departments_config()["departments"]}  # the shipped defaults
from app.datasets import load_dataset, profile
from app.sandbox import SandboxError, run_code, validate
from conftest import SAMPLES

SALES = SAMPLES / "sales" / "sales_by_branch_en.csv"
DS = [{"name": "sales", "path": str(SALES), "sheet": ""}]


def test_profile_detects_dates_and_columns():
    p = profile(load_dataset(SALES), "sales")
    assert p["rows"] > 1000 and p["date_col"] == "date"
    assert p["date_range"][0] == "2026-06-01"
    assert {"branch", "revenue"} <= {c["name"] for c in p["columns"]}


def test_sandbox_computes_real_numbers():
    expected = float(pd.read_csv(SALES)["revenue"].sum())
    res = run_code("result = df['revenue'].sum()\nprint('ok')", DS)
    assert res["error"] is None and float(res["result_text"]) == pytest.approx(expected)


def test_sandbox_sql_and_table_and_figure():
    res = run_code("result = sql('SELECT branch, SUM(revenue) AS r FROM sales GROUP BY 1 ORDER BY 2 DESC')\n"
                   "fig = px.bar(result, x='branch', y='r')", DS)
    assert res["error"] is None
    assert len(res["table"]["rows"]) == 5 and len(res["figures"]) == 1


@pytest.mark.parametrize("code", [
    "import os", "import subprocess", "open('x.txt','w')", "__import__('os')", "pd.read_csv('/etc/passwd')",
    "df.to_csv('out.csv')", "().__class__.__bases__", "eval('1')", "import socket", "np.load('x.npy')",
])
def test_sandbox_blocks_dangerous_code(code):
    with pytest.raises(SandboxError):
        validate(code)
    assert run_code(code, DS)["error"]


def test_sandbox_blocks_network_and_dynamic_tricks():
    # duckdb external file access is disabled even through SQL
    res = run_code("result = sql(\"SELECT * FROM read_csv('/etc/hosts')\")", DS)
    assert res["error"]
    res = run_code("while True:\n    pass", DS, timeout=3)
    assert "Timeout" in res["error"]


def test_insights_kpis_and_charts():
    a = insights.analyze(load_dataset(SALES), DEPARTMENTS["sales"], "sales", "en")
    labels = [k["label"] for k in a["kpis"]]
    assert "Total sales" in labels and "Units sold" in labels
    assert len(a["charts"]) >= 2 and a["kpis"][0]["delta_pct"] is not None


def test_rag_arabic_bm25(client):
    from app import db
    db.executemany("INSERT INTO chunks(department,file_id,file_name,page,text) VALUES(?,?,?,?,?)", [
        ("qa", 1, "policy.txt", 1, "شكاوى سلامة الغذاء تُغلق خلال 24 ساعة"),
        ("qa", 1, "policy.txt", 1, "المرتجعات تُسحب إذا تجاوزت 2%"),
    ])
    hits = rag.bm25("qa", "ما مدة إغلاق شكوى سلامة الغذاء؟")
    assert hits and "24" in hits[0]["text"]


def test_messy_excel_header_totals_and_collections(tmp_path):
    """Blank rows above the header, a 'Grand Total' row and an unlabeled subtotal row must be cleaned."""
    from app.datasets import read_tables
    rows = [[None] * 6, [None] * 6,
            ["م", "Trade Account", "مبيعات يناير", "مبيعات فبراير", "تحصيل يناير", "المتبقى"],
            [1, "عميل أ ", 100, 120, 80, 40], [2, "عميل ب", 50, 60, 90, -10], [3, "عميل ج", 10, 0, 0, 10],
            [None, None, None, None, None, 999], [None, "Grand Total", 160, 180, 170, 40]]
    p = tmp_path / "m.xlsx"
    pd.DataFrame(rows).to_excel(p, header=False, index=False)
    (sheet, df), = read_tables(p)
    assert list(df.columns)[:3] == ["م", "Trade Account", "مبيعات يناير"] and len(df) == 3
    assert df["Trade Account"].tolist()[0] == "عميل أ"
    a = insights.analyze(df, DEPARTMENTS["collections"], "m", "ar")
    k = {x["label"]: x["value"] for x in a["kpis"]}
    assert k["إجمالي المبيعات"] == 340 and k["إجمالي التحصيل"] == 170 and k["الرصيد المتبقي على العملاء"] == 40
    assert k["نسبة التحصيل من المبيعات"] == 50.0


def test_system_prompt_builds_for_every_department(client):  # client: the DB must exist
    from app.agent import system_prompt
    for d in DEPARTMENTS:
        for lang in ("ar", "en"):
            assert DEPARTMENTS[d]["name"]["en"] in system_prompt(d, lang)


def test_gemini_thought_signature_is_echoed_back(monkeypatch):
    """Gemini 3 rejects a follow-up tool turn (HTTP 400) unless the call's thought_signature is sent back."""
    import asyncio, json
    from app.llm import providers
    sig = {"google": {"thought_signature": "SIG123"}}
    chunk = {"choices": [{"delta": {"tool_calls": [{"index": 0, "id": "c1", "type": "function", "extra_content": sig,
                                                    "function": {"name": "run_python", "arguments": "{\"code\": \"result=1\"}"}}]}}]}

    async def fake(url, headers, body, who):
        yield "data: " + json.dumps(chunk)
        yield "data: [DONE]"

    monkeypatch.setattr(providers, "_post_stream", fake)
    p = providers.OpenAICompatProvider("gemini", "http://x", "k", "m")

    async def run():
        return [e async for e in p.stream("sys", [{"role": "user", "content": "q"}], [{"name": "run_python", "description": "d", "parameters": {}}])]

    (call,) = asyncio.run(run())
    assert call["extra"] == sig
    sent = p._msgs("sys", [{"role": "user", "content": "q"}, {"role": "assistant", "content": "", "tool_calls": [call]},
                           {"role": "tool", "tool_call_id": "c1", "name": "run_python", "content": "1"}])
    assert sent[2]["tool_calls"][0]["extra_content"] == sig


def test_large_floats_print_in_full():
    # the model copies numbers from this text: 1.356140e+06 made it invent decimals
    res = run_code("import pandas as pd\nresult = pd.DataFrame({'m': ['a', 'b'], 's': [1356139.8195, 911319.781]})\nprint(result['s'].sum())", DS)
    assert res["error"] is None
    assert "1356139.82" in res["result_text"] and "e+06" not in res["result_text"] + res["stdout"]


def test_groupby_table_keeps_labels():
    res = run_code("result = df.groupby('branch')['revenue'].agg(['sum', 'count'])", DS)
    assert res["error"] is None and res["table"]["columns"][0] == "branch"
