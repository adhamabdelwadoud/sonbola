# سنبلة 🌾 Sanbula — محلل بيانات الوفرة للمخبوزات / Alwafra Bakery AI Data Analyst

---
## العربية

**سنبلة** مساعد ذكي (محادثة) يحلل ملفات كل قسم: عند رفع الملفات يكتب **تقرير رؤى** تلقائياً (مؤشرات، رسوم، مخاطر، توصيات)، ثم تسأله أي سؤال والإجابات الرقمية تأتي من **كود Python/SQL يُنفَّذ فعلاً** على بياناتك (وليس تخميناً)، وأسئلة المستندات (PDF/Word) عبر RAG مع ذكر المصدر. مجاني ومفتوح المصدر، ويعمل محلياً افتراضياً عبر Ollama.

### التشغيل على ويندوز (خطوة بخطوة)
1. ثبّت **Python 3.11 أو 3.12** (يُفضّل) و**Node.js 20+** و[Ollama](https://ollama.com/download).
2. افتح PowerShell وحمّل النموذجين: `ollama pull qwen2.5:7b` ثم `ollama pull nomic-embed-text`
3. في مجلد المشروع: `copy .env.example .env` ثم عدّل `ADMIN_PASSWORD` و`SECRET_KEY`.
4. ثبّت المكتبات: `pip install -r requirements.txt`
5. شغّل: `start-windows.bat` (أو يدوياً: `cd backend && python -m uvicorn app.main:app --port 8000` وفي نافذة أخرى `cd frontend && npm install && npm run dev`).
6. افتح http://localhost:5173 وسجّل الدخول بـ `ADMIN_USER` / `ADMIN_PASSWORD`.
7. جرّب ملفات `sample_data/<القسم>/` (اسحبها إلى المحادثة).
8. ضع شعارك في `assets/alwafra-logo.png`.

**Docker:** `docker compose up --build` ثم http://localhost:3000 (يشغّل Ollama ويحمّل النماذج تلقائياً).

### تبديل مزوّد الذكاء الاصطناعي (إعداد واحد في `.env`)
`LLM_PROVIDER=ollama` (افتراضي، محلي) | `gemini` | `groq` | `anthropic` — مع وضع المفتاح المناسب (`GEMINI_API_KEY`…). عند اختيار مزوّد سحابي تظهر **تحذيرات خصوصية** في الإعدادات لأن أجزاء من البيانات تُرسل للخدمة الخارجية. استخدم نموذجاً يدعم الأدوات (qwen2.5، llama3.1، gpt-oss).

### إضافة قسم جديد
افتح `config/departments.json` وأضف عنصراً في `departments` (id، الاسم بالعربي/الإنجليزي، KPIs بكلمات مفتاحية لمطابقة الأعمدة، القاموس، الأسئلة المقترحة). أعد تشغيل الخادم. هذه الإعدادات تُمرَّر تلقائياً لتعليمات الوكيل.

### الأمان
كلمات المرور مُجزّأة (PBKDF2)، أدوار: مدير نظام (كل الأقسام) ومدير قسم (قسمه فقط)، والتحقق من نوع/حجم الملفات. الكود المُنفَّذ يعمل في عملية معزولة: قائمة استيراد بيضاء، بلا شبكة، بلا كتابة ملفات، مهلة 30 ثانية. هذا عزل "بأقصى جهد"؛ ويوفّر Docker عزلاً إضافياً.

### الاختبارات
`cd backend && python -m pytest -q`

---
## English

**Sanbula** is a chat-based data analyst per department. Upload files → an automatic **insights report** (KPI cards, charts, anomalies, recommendations). Then ask anything: numeric answers come from **Python/SQL actually executed** in a restricted sandbox over your data; PDF/Word questions use RAG with citations. Free, open source, local by default (Ollama).

### Windows install
1. Install **Python 3.11/3.12** (recommended), **Node.js 20+**, and [Ollama](https://ollama.com/download).
2. `ollama pull qwen2.5:7b` and `ollama pull nomic-embed-text`
3. `copy .env.example .env`, then set `ADMIN_PASSWORD` and `SECRET_KEY`.
4. `pip install -r requirements.txt`
5. Run `start-windows.bat` (or start the backend and `npm run dev` manually as above).
6. Open http://localhost:5173, log in, drag files from `sample_data/<department>/` into the chat.
7. Put your logo at `assets/alwafra-logo.png`.

**Docker:** `docker compose up --build` → http://localhost:3000.

### Switch LLM provider
Set `LLM_PROVIDER` in `.env` to `ollama` (default) · `gemini` · `groq` · `anthropic` and fill the matching API key. Settings shows a privacy warning for cloud providers. Use a tool-calling model.

### Add a department
Add an entry to `config/departments.json` (id, ar/en names, KPIs with column-matching keywords, glossary, starter questions) and restart the backend.

### Architecture
`backend/app` — FastAPI: `agent.py` (tool loop + report), `tools.py` (list_datasets, describe_dataset, run_python, search_documents, make_chart), `sandbox*.py`, `insights.py`, `rag.py` (ChromaDB vectors when available, Arabic-aware BM25 fallback), `llm/` providers. `frontend/` — React + Vite + Tailwind (brand tokens in `tailwind.config.js`). SQLite + local disk storage in `data/`.

### Notes
- Python 3.14 has no ChromaDB wheel yet: RAG automatically falls back to keyword search. Use 3.12 (or Docker) for vector search.
- PDF export uses the browser's print dialog ("Save as PDF"), which renders Arabic perfectly.
- Tests: `cd backend && python -m pytest -q`
