# سنبلة 🌾 Sanbula — محلل بيانات الوفرة للمخبوزات / Alwafra Bakery AI Data Analyst

---
## العربية

**سنبلة** مساعد ذكي (محادثة) يحلل ملفات كل قسم: عند رفع الملفات يكتب **تقرير رؤى** تلقائياً (مؤشرات، رسوم، مخاطر، توصيات)، ثم تسأله أي سؤال والإجابات الرقمية تأتي من **كود Python/SQL يُنفَّذ فعلاً** على بياناتك (وليس تخميناً)، وأسئلة المستندات (PDF/Word) مع ذكر المصدر. يعتمد على Google Gemini.

## التثبيت على جهاز العميل (Windows) — بدون أي أوامر
1. من صفحة المشروع على GitHub اضغط **Code ← Download ZIP**، ثم فك الضغط في مجلد ثابت (مثلاً `المستندات\Sanbula`).
2. اضغط مرتين على **`Install Sanbula.bat`** واضغط **تثبيت**. البرنامج يثبّت Python والمكتبات تلقائياً (يحتاج إنترنت، 5–15 دقيقة) وينشئ اختصار **Sanbula** على سطح المكتب.
3. يفتح سنبلة في المتصفح على **معالج الإعداد**: إنشاء حساب مدير النظام ← لصق مفتاح Google Gemini (مع شرح خطوة بخطوة للحصول عليه) ← اختيار العملة.
4. بعد ذلك كل شيء من **الإعدادات** داخل التطبيق: مفتاح الذكاء الاصطناعي، الأقسام (تفعيل/إيقاف، إضافة، تعديل، ترتيب، حذف)، المستخدمون (إضافة، تغيير كلمة المرور، حذف)، العملة.

التشغيل اليومي: اختصار **Sanbula** على سطح المكتب. تظهر أيقونة سنبلة بجانب الساعة: زر أيمن ← **فتح** أو **إيقاف**.
البيانات تُحفظ في مجلد `data` داخل مجلد البرنامج (انسخه احتياطياً). سجل التثبيت: `install-log.txt`.

### للمطوّرين
- الخادم: `cd backend && python -m uvicorn app.main:app --port 8000` — الواجهة: `cd frontend && npm install && npm run dev` (http://localhost:5173).
- بعد أي تعديل في الواجهة شغّل `npm run build` وارفع مجلد `frontend/dist` (العميل لا يحتاج Node.js لأن الخادم يقدّم هذا المجلد).
- الاختبارات: `cd backend && python -m pytest -q`
- `config/departments.json` = الأقسام الافتراضية فقط؛ بعد أي تعديل من الإعدادات تُحفظ الأقسام في قاعدة البيانات.

### الأمان
كلمات المرور مُجزّأة (PBKDF2)، أدوار: مدير نظام ومدير قسم. الخادم المحلي يستمع على `127.0.0.1` فقط. مفتاح Gemini يُحفظ في قاعدة البيانات المحلية ولا يُعرض كاملاً في الواجهة. الكود المُنفَّذ يعمل في عملية معزولة: قائمة استيراد بيضاء، بلا شبكة، بلا كتابة ملفات، مهلة 30 ثانية.

---
## English

**Sanbula** is a chat-based data analyst per department. Upload files → an automatic **insights report** (KPI cards, charts, anomalies, recommendations). Then ask anything: numeric answers come from **Python/SQL actually executed** in a restricted sandbox over your data; PDF/Word questions use document search with citations. The AI model is **Google Gemini**.

### Install on the client's PC (Windows) — no commands
1. On GitHub click **Code → Download ZIP** and extract it to a permanent folder (e.g. `Documents\Sanbula`).
2. Double-click **`Install Sanbula.bat`** and click **Install**. It installs Python and the libraries (internet needed, 5–15 min) and creates a **Sanbula** desktop shortcut.
3. Sanbula opens in the browser on the **setup wizard**: create the admin account → paste a Google Gemini key (step-by-step help included) → pick the currency.
4. Everything else is in **Settings**: AI key, departments (on/off, add, edit, reorder, delete), users (add, reset password, delete), currency.

Daily use: the **Sanbula** desktop shortcut. A tray icon appears near the clock: right-click → **Open** or **Stop**. Data lives in the `data` folder (back it up). Install log: `install-log.txt`.

### Developers
- Backend `cd backend && python -m uvicorn app.main:app --port 8000`; frontend `cd frontend && npm install && npm run dev`.
- After UI changes run `npm run build` and commit `frontend/dist` (the backend serves it, so clients need no Node.js).
- Tests: `cd backend && python -m pytest -q`. Server deployment: see `DEPLOY.md` (set `ADMIN_PASSWORD` + `APP_ENV=production`).
- `config/departments.json` holds the default departments; once edited in Settings, departments are stored in the database.

### Architecture
`backend/app` — FastAPI: `agent.py` (tool loop + report), `tools.py`, `sandbox*.py`, `insights.py`, `rag.py` (Arabic-aware BM25), `llm/` providers. `frontend/` — React + Vite + Tailwind. `installer/` — Windows installer window + tray launcher (PowerShell). SQLite + local disk storage in `data/`.
