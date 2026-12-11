"""Sanbula: the tool-calling agent loop + the automatic insights report. Both yield SSE-ready event dicts.

Events: status{text} | block{block} | token{text} | done{message_id} | error{text}
"""
import asyncio
import json
import re

from . import config, db, insights
from .datasets import load_dataset
from .llm import LLMError, get_provider
from .tools import TOOLS, call_tool, datasets_for, docs_for, schema_summary

MAX_STEPS = 6


class Builder:
    """Accumulates the assistant message blocks exactly the way the frontend reducer does."""

    def __init__(self):
        self.blocks: list[dict] = []

    def token(self, text: str) -> dict:
        if self.blocks and self.blocks[-1]["type"] == "markdown":
            self.blocks[-1]["text"] += text
        else:
            self.blocks.append({"type": "markdown", "text": text})
        return {"type": "token", "text": text}

    def block(self, b: dict) -> dict:
        self.blocks.append(b)
        return {"type": "block", "block": b}

    def sep(self) -> list[dict]:
        if self.blocks and self.blocks[-1]["type"] == "markdown" and not self.blocks[-1]["text"].endswith("\n\n"):
            return [self.token("\n\n")]
        return []

    def pop(self) -> dict:
        self.blocks.pop()
        return {"type": "pop"}

    def reset(self) -> dict:
        self.blocks = []
        return {"type": "reset"}

    def text(self) -> str:
        return "\n".join(b["text"] for b in self.blocks if b["type"] == "markdown")


def currency_rule() -> str:
    c = config.current_currency()
    if c == "NONE":
        return "Currency: none - write money amounts as plain numbers, never add a currency name or symbol (no جنيه/ريال/SAR/EGP/$)."
    ar, en = config.CURRENCIES[c]
    return f"Currency: {c} - every money amount is in {en} ({ar}); ALWAYS put the currency after every money amount: in Arabic «**1,234.50** {ar.split()[0]}», in English «**1,234.50** {c}». Never use any other currency (earlier messages may show an old currency - ignore it)."


def system_prompt(dept_id: str, lang: str) -> str:
    d = config.departments()[dept_id]
    kpis = "\n".join(f"- {k['name']['en']} / {k['name']['ar']} (aggregation: {k.get('agg') or ('ratio ' + ' / '.join(k['ratio_of']) + ' x100' if k.get('ratio_of') else 'n/a')}, good direction: {k.get('good') or 'n/a'}{'; keywords: ' + ', '.join(k['keywords']) if k.get('keywords') else ''}{'; one column per month: sum ALL matching columns' if k.get('multi') else ''}{'; EXCLUDE columns containing: ' + ', '.join(k['exclude']) if k.get('exclude') else ''})" for k in d["kpis"])
    gloss = "\n".join(f"- {k}: {v}" for k, v in d["glossary"].items())
    return f"""You are **Sanbula (سنبلة)**, the friendly, concise, professional data analyst of Alwafra Bakery (الوفرة للمخبوزات).
You are working ONLY inside the department: {d['name']['en']} / {d['name']['ar']}. Never use or mention data of other departments.
{currency_rule()} Reply in the SAME language as the user's sentence (Egyptian/Modern Standard Arabic or English): an English question that quotes Arabic column names is still English -> answer in English. Default UI language: {'Arabic' if lang == 'ar' else 'English'}.

RULES
1. Every number you state MUST come from a tool result (run_python / make_chart / search_documents). Never guess or estimate. If the data cannot answer, say so and say which data is needed.
2. For any calculation call run_python with pandas/duckdb code. Put the final DataFrame/value in `result`. Check results; if an error occurs, fix the code and retry.
3. For questions about documents/policies call search_documents and cite the file name and page.
4. If the request is ambiguous (which branch? which month?), ask ONE short clarifying question before computing.
5. State assumptions and how each figure was calculated in one short line (the code is shown to the user automatically).
6. ALWAYS use the exact dataset and column names from AVAILABLE DATA (copy them, Arabic included). If several sheets look alike, use the one marked [MAIN TABLE] and say which one you used. Unsure about columns? call describe_dataset first.
7. Wide tables (one column per month) are normal: sum the needed columns, e.g. df[[c for c in df.columns if 'تحصيل' in c]].
8. Example of the expected style (top customers by a column):
   run_python(code="result = df.nlargest(10, 'المتبقى')[['Trade Account', 'المتبقى']]")  -> then explain the result in 2-3 lines.
9. Never answer a data question from memory or from the question itself: call a tool first.
10. If the question is about another department or about data that is NOT in AVAILABLE DATA (e.g. production waste while you are in Collections), do NOT run code: say in one sentence that it is outside this department's data and what data/department is needed.
11. No greetings or self-introductions: go straight to the answer.
12. Always name the exact column(s) you used. If two columns could match (e.g. two balance columns), use the one named in the KPI/glossary and mention the other.
13. Be brief: short paragraphs or bullets, key numbers in bold. Format numbers clearly (thousands separators, 1-2 decimals).
14. Copy every number EXACTLY as it appears in the tool output (round only to 2 decimals). Never retype a whole result table in markdown: the table and charts from run_python are already shown to the user - summarize the 2-4 key points instead.
15. Counting customers/rows: count ROWS (each row is one account), not unique names; never use set() on names. If names are duplicated, mention it.

DEPARTMENT KPIs
{kpis}

GLOSSARY
{gloss}

AVAILABLE DATA (department-scoped)
{schema_summary(dept_id)}
"""


def history_for(conv_id: int, limit: int = 14) -> list[dict]:
    out = []
    for m in db.get_messages(conv_id)[-limit:]:
        if m["role"] == "user":
            text = "\n".join(b.get("text", "") if b["type"] == "markdown" else f"[uploaded files: {', '.join(b.get('files', []))}]" for b in m["blocks"])
        else:
            text = "\n".join(b["text"] for b in m["blocks"] if b["type"] == "markdown")
            if any(b["type"] in ("chart", "kpis") for b in m["blocks"]):
                text += "\n[charts/KPI cards were shown]"
        if text.strip():
            out.append({"role": m["role"], "content": text})
    return out


async def chat_stream(dept_id: str, conv_id: int, text: str, lang: str):
    b = Builder()
    try:
        provider = get_provider()
        hist = history_for(conv_id)
        if hist and hist[-1] == {"role": "user", "content": text}:  # the endpoint already saved this question
            hist = hist[:-1]
        messages = hist + [{"role": "user", "content": text}]
        system = system_prompt(dept_id, lang)
        nudged = retried_short = used_tools = False
        for step in range(MAX_STEPS):
            yield {"type": "status", "text": "thinking"}
            buf, calls = "", []
            if step:
                for e in b.sep():
                    yield e
            async for ev in provider.stream(system, messages, TOOLS):
                if ev["type"] == "text":
                    buf += ev["text"]
                    yield b.token(ev["text"])
                else:
                    calls.append(ev)
            if not calls:
                # numbers stated without any tool call = a guess -> discard it and force a computation (once).
                # Honest replies without numbers ("not in this department's data", clarifying questions) are kept.
                has_data = bool(datasets_for(dept_id))
                if step == 0 and has_data and re.search(r"\d", buf) and not nudged:
                    nudged = True
                    yield b.reset()
                    messages.append({"role": "assistant", "content": buf})
                    messages.append({"role": "user", "content": f'The user asked: "{text}". You stated numbers without using a tool. Do NOT guess: call run_python (or search_documents for documents) to compute the answer from the data, then answer from its result.'})
                    continue
                # provider glitch: a tool-based answer that was cut off after a few characters -> ask once for the full answer
                if used_tools and 0 < len(buf.strip()) < 25 and not buf.strip().endswith((".", "!", "؟", "?", ":", "*", ")")) and not retried_short and b.blocks and b.blocks[-1]["type"] == "markdown":
                    retried_short = True
                    yield b.pop()
                    messages.append({"role": "assistant", "content": buf})
                    messages.append({"role": "user", "content": "Your reply was cut off. Give the complete answer now, using the tool results above."})
                    continue
                break
            messages.append({"role": "assistant", "content": buf, "tool_calls": calls})
            used_tools = True
            for c in calls:
                yield {"type": "status", "text": f"tool:{c['name']}"}
                out, blocks = await call_tool(c["name"], c["args"], dept_id)
                for blk in blocks:
                    if blk["type"] in ("table", "chart") and any(x["type"] == blk["type"] and x.get("rows", x.get("figure")) == blk.get("rows", blk.get("figure")) for x in b.blocks):
                        continue  # same table/chart already shown in this answer (model re-ran similar code)
                    yield b.block(blk)
                messages.append({"role": "tool", "tool_call_id": c["id"], "name": c["name"], "content": out})
        else:
            yield b.token("\n\n" + ("وصلت للحد الأقصى من الخطوات. جرّب سؤالاً أبسط." if lang == "ar" else "Step limit reached. Try a simpler question."))
    except LLMError as e:
        yield b.block({"type": "error", "text": str(e)})
    except Exception as e:  # noqa: BLE001
        yield b.block({"type": "error", "text": f"{type(e).__name__}: {e}"})
    mid = db.add_message(conv_id, "assistant", b.blocks)
    yield {"type": "done", "message_id": mid}


NARRATIVE_PROMPT = """You are Sanbula (سنبلة), bakery data analyst. Write the insights report text for the {dept} department, in {language}.
Use ONLY the facts JSON below (computed by code) - do not invent numbers. No greeting or self-introduction: start directly with the first heading.
- "value" of a KPI is the TOTAL over the whole file. "delta_pct" is NOT the change of the total: it compares the period in "delta_label"
  (e.g. last month vs the month before). Always write it with its delta_label, e.g. "+1.6% (نوفمبر مقابل أكتوبر)".
- Each fact block belongs to one table ("file"); if there are several tables, they may be overlapping views of the same customers: report
  the first (main) table and mention the others only briefly, naming the table.
Use exactly these markdown sections (### headings):
### {h_sum}  (3-5 bullets with the key numbers in bold)
### {h_risk}  (anomalies and risks, bullets)
### {h_rec}  (3-5 concrete, actionable recommendations)
### {h_q}  (2-3 follow-up questions the user can ask you next)
Be concise and practical. {currency} KPI glossary: {gloss}

FACTS:
{facts}
"""


async def insights_stream(dept_id: str, conv_id: int, file_ids: list[int], lang: str):
    b = Builder()
    dept = config.departments()[dept_id]
    try:
        yield {"type": "status", "text": "analyzing"}
        wanted = set(file_ids)
        files = [f for f in db.query("SELECT * FROM files WHERE department=? ORDER BY id", (dept_id,)) if f["id"] in wanted]
        ds = [d for d in datasets_for(dept_id) if d["file"] in {f["name"] for f in files}]
        facts, profiles = [], []
        yield b.block({"type": "markdown", "text": f"## {'تقرير الرؤى' if lang == 'ar' else 'Insights report'} — {dept['name'][lang]}\n\n"})
        if len(ds) > 3:
            names = "، ".join(d["name"] for d in ds[3:])
            yield b.block({"type": "markdown", "text": ("> حلّلت أول 3 جداول فقط في التقرير، وباقي الجداول متاحة لأسئلتك في المحادثة: " if lang == "ar" else "> The report covers the first 3 tables; the others are available for your questions: ") + names + "\n\n"})
        for d in ds[:3]:
            df = await asyncio.to_thread(load_dataset, d["path"], d["sheet"] or None)
            a = await asyncio.to_thread(insights.analyze, df, dept, d["name"], lang)
            facts.append(a)
            profiles.append(a["profile"])
        if profiles:
            yield b.block({"type": "profile", "files": profiles})
        for a in facts:
            if a["kpis"]:
                yield b.block({"type": "kpis", "dataset": a["profile"]["name"], "items": a["kpis"]})
            for ch in a["charts"][:4]:
                yield b.block(ch)
        docs = [f for f in files if f["kind"] == "doc"]
        doc_facts = []
        for f in docs:
            meta = json.loads(f["meta"] or "{}")
            doc_facts.append({"document": f["name"], "chunks": meta.get("chunks"), "excerpt": meta.get("preview", "")})
        if doc_facts:
            yield b.block({"type": "markdown", "text": ("تمت فهرسة المستندات: " if lang == "ar" else "Documents indexed: ") + "، ".join(d["document"] for d in doc_facts) + "\n\n"})
        if not facts and not doc_facts:
            yield b.block({"type": "error", "text": "No readable files to analyze."})
        else:
            # ---- narrative written by the LLM, streamed; deterministic fallback if the provider is down
            slim = [{"file": a["profile"]["name"], "rows": a["profile"]["rows"], "date_range": a["profile"]["date_range"],
                     "missing_pct": a["profile"]["missing_pct"], "duplicates": a["profile"]["duplicates"],
                     "kpis": [{k: v for k, v in x.items() if k in ("label", "value", "agg", "delta_pct", "delta_label", "delta_days", "good")} for x in a["kpis"]],
                     "top_bottom": a["top"], "anomalies": a["anomalies"]} for a in facts] + doc_facts
            gloss = "; ".join(f"{k}: {v}" for k, v in dept["glossary"].items())
            prompt = NARRATIVE_PROMPT.format(currency=currency_rule(),
                dept=dept["name"]["en"], language="Arabic (Egyptian-friendly Modern Standard)" if lang == "ar" else "English", gloss=gloss,
                h_sum="الملخص التنفيذي" if lang == "ar" else "Executive summary", h_risk="المخاطر والشذوذ" if lang == "ar" else "Anomalies & risks",
                h_rec="التوصيات" if lang == "ar" else "Recommendations", h_q="أسئلة يمكنني الإجابة عنها" if lang == "ar" else "Questions I can answer next",
                facts=json.dumps(slim, ensure_ascii=False, default=str)[:9000])
            streamed = False
            try:
                async for ev in get_provider().stream("You are a precise bakery data analyst.", [{"role": "user", "content": prompt}], None):
                    if ev["type"] == "text":
                        streamed = True
                        yield b.token(ev["text"])
            except LLMError as e:
                if streamed:
                    yield b.token(f"\n\n{e}")
                else:
                    note = ("" if config.LLM_PROVIDER == "mock" else
                            f"> {'تعذّر الاتصال بالنموذج اللغوي، هذا ملخص آلي مبني على الحسابات فقط.' if lang == 'ar' else 'The LLM is unreachable; this is an automatic summary built from the computed figures only.'} ({e})\n\n")
                    if note:
                        yield b.token(note)
                    yield b.token(insights.fallback_narrative(facts, dept, lang))
    except Exception as e:  # noqa: BLE001
        yield b.block({"type": "error", "text": f"{type(e).__name__}: {e}"})
    mid = db.add_message(conv_id, "assistant", b.blocks, kind="report")
    yield {"type": "done", "message_id": mid}
