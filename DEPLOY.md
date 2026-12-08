# نشر سنبلة مجاناً / Free deployment

## الفكرة (Architecture)
```
المتصفح ──► Vercel (الواجهة، مجاني) ──API──► Render (الباك-إند، مجاني) ──► Gemini
                                                   │
                                                   └──► Neon (قاعدة بيانات Postgres، مجانية: المستخدمون والمحادثات والملفات)
```
- **Vercel** يستضيف الواجهة فقط (لا يصلح للباك-إند).
- **Render المجاني** يمسح القرص عند كل إعادة تشغيل وينام بعد 15 دقيقة خمول ⇒ كل البيانات تُحفظ في **Neon**، والملفات المرفوعة تُحفظ داخل قاعدة البيانات وتُستعاد تلقائياً.
- أول فتح بعد الخمول يستغرق **حوالي دقيقة** (الخادم يستيقظ)، وتظهر رسالة بذلك في شاشة الدخول.

*Frontend on Vercel (free), backend on Render free (no disk, sleeps when idle), all data in a free Neon Postgres, AI by Gemini.*

## 0) الحسابات (كلها مجانية، أنت تنشئها بنفسك)
GitHub · Neon (neon.tech) · Render (render.com) · Vercel (vercel.com) · Google AI Studio (مفتاح Gemini).

## 1) قاعدة البيانات على Neon
1. Neon → **New Project** (اختر منطقة قريبة من منطقة Render، مثل Frankfurt).
2. انسخ **Connection string** (يبدأ بـ `postgresql://` وينتهي بـ `?sslmode=require`). هذا هو `DATABASE_URL`.
3. الجداول تُنشأ تلقائياً عند أول تشغيل للباك-إند.

## 2) GitHub
```bash
cd sonbola
git status        # تأكد أنه لا يظهر .env ولا data/ ولا أي ملف xlsx حقيقي ولا SANBULA_PROJECT_LOG.txt
git remote add origin https://github.com/<you>/sonbola.git
git push -u origin main
```
اجعل المستودع **Private**. GitHub Actions يشغّل الاختبارات على SQLite وعلى Postgres وبناء الواجهة تلقائياً.

## 3) الباك-إند على Render (Free)
1. Render → **New → Blueprint** → اختر المستودع (يقرأ `render.yaml`، الخطة `free`).
2. أدخل القيم المطلوبة:
   - `DATABASE_URL`: رابط Neon.
   - `ADMIN_PASSWORD`: 10 أحرف على الأقل (الخادم يرفض الإقلاع بكلمة المرور الافتراضية).
   - `GEMINI_API_KEY`: من Google AI Studio.
   - `CORS_ORIGINS`: رابط Vercel (تضيفه بعد الخطوة 4، مثل `https://sanbula.vercel.app`).
3. افتح `https://<your-api>.onrender.com/api/health` ← `{"ok":true}`.

## 4) الواجهة على Vercel
1. Vercel → **Add New Project** → استورد المستودع (يقرأ `vercel.json`، لا تغيّر Root Directory).
2. Environment Variables: `VITE_API` = رابط Render (بدون `/` في النهاية) ثم Deploy.
3. ضع رابط Vercel في `CORS_ORIGINS` على Render.
4. سجّل الدخول بـ `admin` وكلمة المرور، ثم: الإعدادات ← العملة، وأضف مستخدماً لكل قسم.

## نسيت كلمة مرور المدير؟
Render → Environment: ضع `RESET_ADMIN_PASSWORD=1` و`ADMIN_PASSWORD=<الجديدة>` ← أعد التشغيل ← سجّل الدخول ← **احذف** `RESET_ADMIN_PASSWORD`.
على جهاز فيه سطر أوامر: `cd backend && python -m app.manage reset-password admin <new-password>`.
أي مستخدم يغيّر كلمة مروره من: الإعدادات ← تغيير كلمة المرور.

## حدود الخطة المجانية
| | الحد |
|---|---|
| Render free | 512MB ذاكرة، ينام بعد 15 دقيقة، الإيقاظ ~دقيقة، 750 ساعة/شهر |
| Neon free | 0.5GB تخزين (يكفي مئات ملفات Excel بحجم ملف التحصيل) |
| Gemini free | حدود طلبات في الدقيقة/اليوم؛ **في الطبقة المجانية قد تستخدم Google البيانات لتحسين منتجاتها** ⇒ للبيانات الحقيقية استخدم مفتاحاً مدفوعاً |
| Vercel Hobby | للاستخدام غير التجاري؛ للاستخدام التجاري يلزم Pro |

## الخصوصية
بيانات العملاء ستكون على Neon وRender، وتُرسل أجزاء منها إلى Gemini. تأكد أن هذا مقبول للعميل.
