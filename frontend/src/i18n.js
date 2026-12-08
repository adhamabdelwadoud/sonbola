import { createContext, useContext } from 'react'

export const STR = {
  ar: {
    appName: 'سنبلة', company: 'الوفرة للمخبوزات', hello: 'أهلاً، أنا سنبلة', helloSub: 'مساعدك لتحليل بيانات الوفرة',
    pickDept: 'اختر القسم للبدء', starters: 'جرّب أحد هذه الأسئلة', placeholder: 'اكتب سؤالك عن بيانات القسم…',
    attach: 'إرفاق ملفات', send: 'إرسال', newChat: 'محادثة جديدة', departments: 'الأقسام', history: 'المحادثات السابقة',
    files: 'ملفات القسم', noFiles: 'لا توجد ملفات بعد. اسحب الملفات هنا أو اضغط زر الإرفاق', delete: 'حذف', settings: 'الإعدادات',
    logout: 'تسجيل الخروج', login: 'تسجيل الدخول', username: 'اسم المستخدم', password: 'كلمة المرور', loginFail: 'بيانات الدخول غير صحيحة',
    uploading: 'جاري رفع الملفات…', analyzing: 'جاري تحليل الملفات…', thinking: 'سنبلة تفكر…', tool: 'أحسب من البيانات…',
    copy: 'نسخ', scrollDown: 'الانتقال لآخر المحادثة', copied: 'تم النسخ', exportPdf: 'تصدير PDF', how: 'كيف حسبت هذا؟', profile: 'ملف تعريف البيانات',
    rows: 'صف', cols: 'عمود', missing: 'ناقص', dups: 'مكرر', sources: 'المصادر', vsPrev: 'مقارنة بالفترة السابقة',
    language: 'اللغة', theme: 'المظهر', light: 'فاتح', dark: 'داكن', provider: 'مزود الذكاء الاصطناعي', model: 'النموذج',
    cloudWarn: 'المزود الحالي سحابي: سيتم إرسال ملخصات وأجزاء من بياناتك إلى خدمة خارجية. للخصوصية الكاملة استخدم Ollama المحلي.',
    localOk: 'كل شيء يعمل محلياً على جهازك، ولا تغادر البيانات الخادم.', addUser: 'إضافة مستخدم', chatName: 'اسم المحادثة', rename: 'إعادة التسمية', save: 'حفظ', cancel: 'إلغاء', waking: 'الخادم يستيقظ بعد فترة خمول، قد يستغرق ذلك دقيقة…', changePw: 'تغيير كلمة المرور', currentPw: 'كلمة المرور الحالية', newPw: 'كلمة المرور الجديدة (8 أحرف على الأقل)', pwChanged: 'تم تغيير كلمة المرور', currency: 'العملة', currencyHint: 'تُستخدم في إجابات وتقارير سنبلة لكل المستخدمين', cur_SAR: 'ريال سعودي', cur_EGP: 'جنيه مصري', cur_USD: 'دولار أمريكي', cur_NONE: 'بدون عملة', saved: 'تم الحفظ', role: 'الدور',
    admin: 'مدير النظام (كل الأقسام)', manager: 'مدير قسم', create: 'إنشاء', close: 'إغلاق', dropHere: 'أفلت الملفات هنا لتحليلها',
    chooseDept: 'القسم', userAdded: 'تمت الإضافة', error: 'حدث خطأ', allowed: 'الأنواع المسموحة', menu: 'القائمة',
    uploaded: 'تم رفع', llm_demo: 'وضع تجريبي: لا يوجد نموذج ذكاء اصطناعي متصل، والردود ليست حقيقية. ثبّت Ollama أو ضع مفتاح Gemini/Groq في ملف .env ثم أعد تشغيل الخادم.', llm_ollama_down: 'لا يمكن الوصول إلى Ollama. ثبّته من ollama.com ثم شغّله، وأعد المحاولة.', llm_model_missing: 'نموذج Ollama غير محمّل. نفّذ: ollama pull',  llm_no_key: 'مفتاح API غير موجود في ملف .env للمزود المحدد.', dataRow: 'بيانات', docs: 'مستندات',
  },
  en: {
    appName: 'Sanbula', company: 'Alwafra Bakery', hello: "Hi, I'm Sanbula", helloSub: 'your Alwafra data analyst',
    pickDept: 'Pick a department to start', starters: 'Try one of these', placeholder: "Ask about this department's data…",
    attach: 'Attach files', send: 'Send', newChat: 'New chat', departments: 'Departments', history: 'Previous chats',
    files: 'Department files', noFiles: 'No files yet. Drag files here or tap the attach button', delete: 'Delete', settings: 'Settings',
    logout: 'Log out', login: 'Log in', username: 'Username', password: 'Password', loginFail: 'Wrong username or password',
    uploading: 'Uploading files…', analyzing: 'Analyzing your files…', thinking: 'Sanbula is thinking…', tool: 'Calculating from the data…',
    copy: 'Copy', scrollDown: 'Scroll to latest', copied: 'Copied', exportPdf: 'Export PDF', how: 'How I calculated this', profile: 'Data profile',
    rows: 'rows', cols: 'cols', missing: 'missing', dups: 'duplicates', sources: 'Sources', vsPrev: 'vs previous period',
    language: 'Language', theme: 'Theme', light: 'Light', dark: 'Dark', provider: 'AI provider', model: 'Model',
    cloudWarn: 'The current provider is a cloud service: summaries and parts of your data are sent to an external service. For full privacy use local Ollama.',
    localOk: 'Everything runs locally on your machine; data never leaves the server.', addUser: 'Add user', chatName: 'Chat name', rename: 'Rename', save: 'Save', cancel: 'Cancel', waking: 'The server is waking up after being idle; this can take a minute…', changePw: 'Change password', currentPw: 'Current password', newPw: 'New password (at least 8 characters)', pwChanged: 'Password changed', currency: 'Currency', currencyHint: "Used in Sanbula's answers and reports for all users", cur_SAR: 'Saudi riyal (SAR)', cur_EGP: 'Egyptian pound (EGP)', cur_USD: 'US dollar (USD)', cur_NONE: 'No currency', saved: 'Saved', role: 'Role',
    admin: 'Admin (all departments)', manager: 'Department manager', create: 'Create', close: 'Close', dropHere: 'Drop files here to analyze',
    chooseDept: 'Department', userAdded: 'User added', error: 'Something went wrong', allowed: 'Allowed types', menu: 'Menu',
    uploaded: 'Uploaded', llm_demo: 'Demo mode: no AI model is connected and replies are not real. Install Ollama or put a Gemini/Groq key in .env, then restart the server.', llm_ollama_down: 'Cannot reach Ollama. Install it from ollama.com and start it, then retry.', llm_model_missing: 'The Ollama model is not downloaded. Run: ollama pull', llm_no_key: 'No API key in .env for the selected provider.', dataRow: 'data', docs: 'documents',
  },
}

export const I18n = createContext({ lang: 'ar', t: (k) => k })
export const useI18n = () => useContext(I18n)

export function fmtNum(n, lang, opts = {}) {
  if (n === null || n === undefined || Number.isNaN(n)) return '—'
  const loc = lang === 'ar' ? 'ar-EG-u-nu-latn' : 'en-US'
  const abs = Math.abs(n)
  return new Intl.NumberFormat(loc, abs >= 100000 ? { notation: 'compact', maximumFractionDigits: 1, ...opts } : { maximumFractionDigits: abs < 10 ? 2 : 1, ...opts }).format(n)
}
