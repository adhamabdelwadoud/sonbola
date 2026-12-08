import json

from conftest import SAMPLES


def events(resp):
    return [json.loads(l[6:]) for l in resp.text.splitlines() if l.startswith("data: ")]


def test_auth_required(client):
    assert client.get("/api/config").status_code == 401
    assert client.post("/api/auth/login", json={"username": "admin", "password": "bad"}).status_code == 401


def test_roles_and_isolation(client, admin_headers):
    r = client.post("/api/users", headers=admin_headers, json={"username": "salesmgr", "password": "pass1234", "role": "manager", "department": "sales"})
    assert r.status_code == 200
    tok = client.post("/api/auth/login", json={"username": "salesmgr", "password": "pass1234"}).json()["token"]
    h = {"Authorization": f"Bearer {tok}"}
    cfg = client.get("/api/config", headers=h).json()
    assert [d["id"] for d in cfg["departments"]] == ["sales"]
    assert client.get("/api/departments/finance/files", headers=h).status_code == 403
    assert client.post("/api/users", headers=h, json={"username": "x" * 5, "password": "pass1234", "role": "admin"}).status_code == 403


def test_upload_validation(client, admin_headers):
    r = client.post("/api/departments/sales/files", headers=admin_headers, files=[("files", ("evil.exe", b"MZ...", "application/octet-stream"))])
    assert r.status_code == 422 and "Unsupported" in r.text
    r = client.post("/api/departments/sales/files", headers=admin_headers, files=[("files", ("fake.pdf", b"not a pdf", "application/pdf"))])
    assert r.status_code == 422


def test_upload_insights_chat_flow(client, admin_headers):
    f = SAMPLES / "sales" / "sales_by_branch_en.csv"
    r = client.post("/api/departments/sales/files", headers=admin_headers, files=[("files", (f.name, f.read_bytes(), "text/csv"))])
    assert r.status_code == 200, r.text
    fid = r.json()["files"][0]["id"]
    assert r.json()["files"][0]["rows"] > 1000
    cid = client.post("/api/conversations", headers=admin_headers, json={"department": "sales"}).json()["id"]

    ev = events(client.post(f"/api/conversations/{cid}/insights", headers=admin_headers, json={"file_ids": [fid], "lang": "ar"}))
    types = [e["type"] for e in ev]
    assert {"status", "block", "token", "done"} <= set(types)
    kinds = [e["block"]["type"] for e in ev if e["type"] == "block"]
    assert "kpis" in kinds and "chart" in kinds and "profile" in kinds

    ev = events(client.post(f"/api/conversations/{cid}/chat", headers=admin_headers, json={"message": "ما إجمالي المبيعات؟", "lang": "ar"}))
    blocks = [e["block"] for e in ev if e["type"] == "block"]
    assert any(b["type"] == "code" and not b["error"] for b in blocks)  # the number came from executed code
    assert ev[-1]["type"] == "done"

    msgs = client.get(f"/api/conversations/{cid}/messages", headers=admin_headers).json()
    assert [m["role"] for m in msgs] == ["user", "assistant", "user", "assistant"] and msgs[1]["kind"] == "report"
    assert client.get("/api/conversations?dept=sales", headers=admin_headers).json()[0]["id"] == cid

    assert client.delete(f"/api/departments/sales/files/{fid}", headers=admin_headers).status_code == 200


def test_document_upload_and_search(client, admin_headers):
    f = SAMPLES / "quality" / "quality_policy.txt"
    r = client.post("/api/departments/quality/files", headers=admin_headers, files=[("files", (f.name, f.read_bytes(), "text/plain"))])
    assert r.status_code == 200 and r.json()["files"][0]["chunks"] >= 1
    from app import rag
    hits = rag.search("quality", "food safety complaint 24 hours")
    assert hits and "24" in hits[0]["text"]


def test_agent_refuses_to_guess_and_forces_a_tool(client, admin_headers, monkeypatch):
    """A weak model that answers a data question straight away must be pushed to compute it."""
    import asyncio
    from app import agent
    from app.llm.base import Provider

    class Lazy(Provider):
        name = "lazy"
        calls = 0

        async def stream(self, system, messages, tools=None):
            Lazy.calls += 1
            if messages[-1]["role"] == "tool":
                yield {"type": "text", "text": "الإجمالي محسوب."}
            elif "do not guess" in messages[-1]["content"].lower():
                yield {"type": "tool_call", "id": "t1", "name": "run_python", "args": {"code": "result = int(df['units_sold'].sum())"}}
            else:
                yield {"type": "text", "text": "الإجمالي حوالي 999 وحدة"}  # a guess

    f = SAMPLES / "sales" / "sales_by_branch_en.csv"
    r = client.post("/api/departments/sales/files", headers=admin_headers, files=[("files", (f.name, f.read_bytes(), "text/csv"))])
    fid = r.json()["files"][0]["id"]
    assert r.json()["files"][0]["datasets"] == ["sales_by_branch_en"]
    cid = client.post("/api/conversations", headers=admin_headers, json={"department": "sales"}).json()["id"]
    monkeypatch.setattr(agent, "get_provider", lambda: Lazy())

    async def run():
        return [e async for e in agent.chat_stream("sales", cid, "كم إجمالي الوحدات المباعة؟", "ar")]

    ev = asyncio.run(run())
    types = [e["type"] for e in ev]
    assert "reset" in types  # the guess was discarded
    assert any(e["type"] == "block" and e["block"]["type"] == "code" and not e["block"]["error"] for e in ev)
    final = client.get(f"/api/conversations/{cid}/messages", headers=admin_headers).json()[-1]
    assert "999" not in str(final["blocks"])
    client.delete(f"/api/departments/sales/files/{fid}", headers=admin_headers)


def test_login_is_rate_limited(client):
    codes = [client.post("/api/auth/login", json={"username": "nobody", "password": "x"}).status_code for _ in range(7)]
    assert codes[:5] == [401] * 5 and codes[5:] == [429, 429]
    assert client.get("/api/health").json() == {"ok": True}


def test_production_guard_rejects_default_secrets(monkeypatch):
    import pytest
    from app import config
    monkeypatch.setattr(config, "APP_ENV", "production")
    monkeypatch.setattr(config, "ADMIN_PASSWORD", "admin123")
    with pytest.raises(RuntimeError, match="ADMIN_PASSWORD"):
        config.assert_production_safe()
    monkeypatch.setattr(config, "ADMIN_PASSWORD", "a-long-strong-password")
    monkeypatch.setattr(config, "SECRET_KEY", "x" * 40)
    monkeypatch.setattr(config, "LLM_PROVIDER", "ollama")
    config.assert_production_safe()  # passes


def _mini_sales(client, admin_headers):
    from conftest import SAMPLES
    f = SAMPLES / "sales" / "sales_by_branch_en.csv"
    r = client.post("/api/departments/sales/files", headers=admin_headers, files=[("files", (f.name, f.read_bytes(), "text/csv"))])
    return r.json()["files"][0]["id"]


def test_honest_out_of_scope_reply_is_kept_and_cut_off_answer_is_retried(client, admin_headers, monkeypatch):
    import asyncio
    from app import agent
    from app.llm.base import Provider

    class P(Provider):
        name = "p"
        mode = "scope"

        async def stream(self, system, messages, tools=None):
            if P.mode == "scope":  # honest refusal, no digits, no tool -> must NOT be discarded
                yield {"type": "text", "text": "هذه البيانات خارج قسم المبيعات، تلزم بيانات قسم الإنتاج."}
            elif messages[-1]["role"] == "tool":
                yield {"type": "text", "text": "أكبر"}  # glitch: cut-off answer
            elif "cut off" in messages[-1]["content"]:
                yield {"type": "text", "text": "الإجمالي هو الرقم المحسوب أعلاه بالكامل."}
            else:
                yield {"type": "tool_call", "id": "t", "name": "run_python", "args": {"code": "result = 1"}}

    fid = _mini_sales(client, admin_headers)
    cid = client.post("/api/conversations", headers=admin_headers, json={"department": "sales"}).json()["id"]
    monkeypatch.setattr(agent, "get_provider", lambda: P())

    async def run(q):
        return [e async for e in agent.chat_stream("sales", cid, q, "ar")]

    ev = asyncio.run(run("كم نسبة الهالك؟"))
    assert "reset" not in [e["type"] for e in ev] and not any(e["type"] == "block" and e["block"]["type"] == "code" for e in ev)
    P.mode = "tool"
    ev = asyncio.run(run("كم الإجمالي؟"))
    assert "pop" in [e["type"] for e in ev]
    last = client.get(f"/api/conversations/{cid}/messages", headers=admin_headers).json()[-1]
    assert "بالكامل" in str(last["blocks"]) and "أكبر" not in "".join(b.get("text", "") for b in last["blocks"] if b["type"] == "markdown")
    client.delete(f"/api/departments/sales/files/{fid}", headers=admin_headers)


def test_currency_setting(client, admin_headers):
    from app import agent
    assert client.get("/api/config", headers=admin_headers).json()["currency"] == "SAR"  # default
    assert client.put("/api/settings", headers=admin_headers, json={"currency": "BTC"}).status_code == 422
    assert client.put("/api/settings", headers=admin_headers, json={"currency": "NONE"}).json()["currency"] == "NONE"
    assert "never add a currency" in agent.currency_rule()
    client.post("/api/users", headers=admin_headers, json={"username": "curmgr", "password": "pass1234", "role": "manager", "department": "sales"})
    h = {"Authorization": "Bearer " + client.post("/api/auth/login", json={"username": "curmgr", "password": "pass1234"}).json()["token"]}
    assert client.put("/api/settings", headers=h, json={"currency": "EGP"}).status_code == 403  # admins only
    assert client.get("/api/config", headers=h).json()["currency"] == "NONE"
    client.put("/api/settings", headers=admin_headers, json={"currency": "SAR"})
    assert "ريال" in agent.currency_rule()


def test_uploaded_file_survives_disk_wipe(client, admin_headers):
    """Free hosts wipe their disk on restart: the file must come back from the DB."""
    from pathlib import Path
    from app import db, tools
    r = client.post("/api/departments/finance/files", headers=admin_headers,
                    files=[("files", ("wipe.csv", "item,amount\nflour,10\nsugar,5\n".encode(), "text/csv"))])
    fid = r.json()["files"][0]["id"]
    row = db.one("SELECT * FROM files WHERE id=?", (fid,))
    Path(row["stored_path"]).unlink()
    Path(row["stored_path"] + ".cache.pkl").unlink(missing_ok=True)
    d = next(x for x in tools.datasets_for("finance") if x["file"] == "wipe.csv")
    assert Path(d["path"]).read_text() .startswith("item,amount")
    client.delete(f"/api/departments/finance/files/{fid}", headers=admin_headers)
    assert db.one("SELECT file_id FROM blobs WHERE file_id=?", (fid,)) is None


def test_change_password(client, admin_headers):
    client.post("/api/users", headers=admin_headers, json={"username": "pwuser", "password": "oldpass12", "role": "manager", "department": "sales"})
    h = {"Authorization": "Bearer " + client.post("/api/auth/login", json={"username": "pwuser", "password": "oldpass12"}).json()["token"]}
    assert client.put("/api/me/password", headers=h, json={"current": "wrong", "new": "newpass123"}).status_code == 400
    assert client.put("/api/me/password", headers=h, json={"current": "oldpass12", "new": "short"}).status_code == 422
    assert client.put("/api/me/password", headers=h, json={"current": "oldpass12", "new": "newpass123"}).json()["ok"]
    assert client.post("/api/auth/login", json={"username": "pwuser", "password": "newpass123"}).status_code == 200
    from app import manage
    assert manage.main(["reset-password", "pwuser", "resetpass99"]) == 0
    assert client.post("/api/auth/login", json={"username": "pwuser", "password": "resetpass99"}).status_code == 200


def test_rename_conversation(client, admin_headers):
    cid = client.post("/api/conversations", headers=admin_headers, json={"department": "sales"}).json()["id"]
    r = client.patch(f"/api/conversations/{cid}", headers=admin_headers, json={"title": "  تحليل   نوفمبر \n"})
    assert r.json()["title"] == "تحليل نوفمبر"
    assert any(c["id"] == cid and c["title"] == "تحليل نوفمبر" for c in client.get("/api/conversations?dept=sales", headers=admin_headers).json())
    assert client.patch(f"/api/conversations/{cid}", headers=admin_headers, json={"title": "   "}).status_code == 422
    client.post("/api/users", headers=admin_headers, json={"username": "other1", "password": "pass1234", "role": "manager", "department": "sales"})
    h = {"Authorization": "Bearer " + client.post("/api/auth/login", json={"username": "other1", "password": "pass1234"}).json()["token"]}
    assert client.patch(f"/api/conversations/{cid}", headers=h, json={"title": "hack"}).status_code == 404  # not the owner


def test_secret_key_generated_and_kept(monkeypatch):
    from app import config, db
    monkeypatch.setattr(config, "SECRET_KEY", "")
    db.init_db()
    first = config.SECRET_KEY
    assert len(first) == 64
    monkeypatch.setattr(config, "SECRET_KEY", "")
    db.init_db()
    assert config.SECRET_KEY == first  # same key after a restart -> logins stay valid
