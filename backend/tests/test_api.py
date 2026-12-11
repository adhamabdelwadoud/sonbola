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
    assert client.get("/api/health").json()["ok"] is True


def test_production_guard_rejects_default_secrets(monkeypatch):
    import pytest
    from app import config
    monkeypatch.setattr(config, "APP_ENV", "production")
    monkeypatch.setattr(config, "ADMIN_PASSWORD", "admin123")
    with pytest.raises(RuntimeError, match="ADMIN_PASSWORD"):
        config.assert_production_safe()
    monkeypatch.setattr(config, "ADMIN_PASSWORD", "a-long-strong-password")
    monkeypatch.setattr(config, "SECRET_KEY", "x" * 40)
    monkeypatch.setattr(config, "LLM_PROVIDER", "gemini")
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


def test_setup_wizard_only_on_a_fresh_install(client, admin_headers, monkeypatch):
    from app import db, main
    from app.llm import providers
    assert client.get("/api/setup").json()["needs_setup"] is False  # conftest created an admin
    body = {"username": "boss", "password": "long-password", "currency": "EGP"}
    assert client.post("/api/setup", json=body).status_code == 409
    assert client.post("/api/setup/test-key", json={"api_key": "x" * 20}).status_code == 403  # after setup: admins only

    monkeypatch.setattr(main, "_needs_setup", lambda: True)  # pretend: no user yet
    monkeypatch.setattr(providers, "check_gemini_key", lambda k, m="": (k == "good-key-123", "ok" if k == "good-key-123" else "invalid_key"))
    assert client.post("/api/setup/test-key", json={"api_key": "bad-key-1234"}).json()["detail"] == "invalid_key"
    assert client.post("/api/setup", json={**body, "api_key": "bad-key-1234"}).status_code == 400
    old_key, old_cur = db.get_setting("gemini_api_key"), db.get_setting("currency")
    r = client.post("/api/setup", json={**body, "api_key": "good-key-123"})
    assert r.status_code == 409  # the conftest admin already exists: the race guard removes the second admin
    assert db.one("SELECT id FROM users WHERE username='boss'") is None
    assert db.get_setting("gemini_api_key") == old_key and db.get_setting("currency") == old_cur


def test_ai_key_saved_masked(client, admin_headers, monkeypatch):
    from app import config, db
    from app.llm import providers
    monkeypatch.setattr(config, "LLM_PROVIDER", "gemini")
    monkeypatch.setattr(providers, "check_gemini_key", lambda k, m="": (k.startswith("AIza"), "ok" if k.startswith("AIza") else "invalid_key"))
    assert client.put("/api/settings/ai", headers=admin_headers, json={"api_key": "nope-nope-nope"}).status_code == 400
    r = client.put("/api/settings/ai", headers=admin_headers, json={"api_key": "AIzaSECRETabcd"})
    assert r.status_code == 200 and r.json()["key_hint"].endswith("abcd")
    llm = client.get("/api/config", headers=admin_headers).json()["llm"]
    assert llm["ok"] and llm["key_hint"].endswith("abcd") and "SECRET" not in str(llm)
    db.execute("DELETE FROM settings WHERE key IN ('gemini_api_key','gemini_model')")


def test_departments_admin(client, admin_headers):
    from app import db
    h = admin_headers
    r = client.post("/api/admin/departments", headers=h, json={"name": {"ar": "المخازن", "en": "Warehouse"}, "icon": "truck",
                                                                "starters": {"ar": ["كم المخزون؟", " "], "en": []}})
    did = r.json()["id"]
    assert did == "warehouse"
    names = [d["id"] for d in client.get("/api/config", headers=h).json()["departments"]]
    assert names[0] == "collections" and names[-1] == "warehouse"
    d = next(x for x in client.get("/api/admin/departments", headers=h).json() if x["id"] == did)
    assert d["starters"]["ar"] == ["كم المخزون؟"] and d["name"]["en"] == "Warehouse"
    # disable -> hidden from chat, unknown for the API; order changes
    client.put(f"/api/admin/departments/{did}", headers=h, json={**{k: d[k] for k in ("name", "description", "icon", "starters")}, "enabled": False})
    assert did not in [x["id"] for x in client.get("/api/config", headers=h).json()["departments"]]
    assert client.get(f"/api/departments/{did}/files", headers=h).status_code == 404
    ids = [x["id"] for x in client.get("/api/admin/departments", headers=h).json()]
    client.put("/api/admin/departments-order", headers=h, json={"ids": [did] + [i for i in ids if i != did]})
    assert client.get("/api/admin/departments", headers=h).json()[0]["id"] == did
    # sales keeps its KPI rules after an edit
    s = next(x for x in client.get("/api/admin/departments", headers=h).json() if x["id"] == "sales")
    client.put("/api/admin/departments/sales", headers=h, json={**{k: s[k] for k in ("name", "description", "icon", "starters")}, "enabled": True})
    from app import config
    assert config.departments()["sales"]["kpis"]
    # delete removes its chats; cannot disable every department
    client.put(f"/api/admin/departments/{did}", headers=h, json={"name": d["name"], "enabled": True})
    cid = client.post("/api/conversations", headers=h, json={"department": did}).json()["id"]
    assert client.delete(f"/api/admin/departments/{did}", headers=h).status_code == 200
    assert db.one("SELECT id FROM conversations WHERE id=?", (cid,)) is None
    assert did not in [x["id"] for x in client.get("/api/admin/departments", headers=h).json()]
    db.execute("DELETE FROM settings WHERE key='departments'")  # back to the shipped defaults


def test_admin_manages_users(client, admin_headers):
    h = admin_headers
    uid = client.post("/api/users", headers=h, json={"username": "temp.user", "password": "pass1234", "role": "manager", "department": "hr"}).json()["id"]
    assert client.put(f"/api/users/{uid}/password", headers=h, json={"password": "newpass99"}).status_code == 200
    assert client.post("/api/auth/login", json={"username": "temp.user", "password": "newpass99"}).status_code == 200
    me = client.get("/api/config", headers=h).json()["user"]["id"]
    assert client.delete(f"/api/users/{me}", headers=h).status_code == 400
    assert client.delete(f"/api/users/{uid}", headers=h).status_code == 200
    assert client.post("/api/auth/login", json={"username": "temp.user", "password": "newpass99"}).status_code == 401
