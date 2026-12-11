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
    addUser: 'إضافة مستخدم', chatName: 'اسم المحادثة', rename: 'إعادة التسمية', save: 'حفظ', cancel: 'إلغاء', waking: 'الخادم يستيقظ بعد فترة خمول، قد يستغرق ذلك دقيقة…', changePw: 'تغيير كلمة المرور', currentPw: 'كلمة المرور الحالية', newPw: 'كلمة المرور الجديدة (8 أحرف على الأقل)', pwChanged: 'تم تغيير كلمة المرور', currency: 'العملة', currencyHint: 'تُستخدم في إجابات وتقارير سنبلة لكل المستخدمين', cur_SAR: 'ريال سعودي', cur_EGP: 'جنيه مصري', cur_USD: 'دولار أمريكي', cur_NONE: 'بدون عملة', saved: 'تم الحفظ', role: 'الدور',
    admin: 'مدير النظام (كل الأقسام)', manager: 'مدير قسم', create: 'إنشاء', close: 'إغلاق', dropHere: 'أفلت الملفات هنا لتحليلها',
    chooseDept: 'القسم', userAdded: 'تمت الإضافة', error: 'حدث خطأ', allowed: 'الأنواع المسموحة', menu: 'القائمة',
    uploaded: 'تم رفع', llm_demo: 'وضع تجريبي: لا يوجد نموذج ذكاء اصطناعي متصل.', llm_no_key: 'لم تتم إضافة مفتاح الذكاء الاصطناعي (Gemini) بعد، لذلك لا يستطيع سنبلة الإجابة.', dataRow: 'بيانات', docs: 'مستندات',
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
    addUser: 'Add user', chatName: 'Chat name', rename: 'Rename', save: 'Save', cancel: 'Cancel', waking: 'The server is waking up after being idle; this can take a minute…', changePw: 'Change password', currentPw: 'Current password', newPw: 'New password (at least 8 characters)', pwChanged: 'Password changed', currency: 'Currency', currencyHint: "Used in Sanbula's answers and reports for all users", cur_SAR: 'Saudi riyal (SAR)', cur_EGP: 'Egyptian pound (EGP)', cur_USD: 'US dollar (USD)', cur_NONE: 'No currency', saved: 'Saved', role: 'Role',
    admin: 'Admin (all departments)', manager: 'Department manager', create: 'Create', close: 'Close', dropHere: 'Drop files here to analyze',
    chooseDept: 'Department', userAdded: 'User added', error: 'Something went wrong', allowed: 'Allowed types', menu: 'Menu',
    uploaded: 'Uploaded', llm_demo: 'Demo mode: no AI model is connected.', llm_no_key: 'The AI (Gemini) key has not been added yet, so Sanbula cannot answer.', dataRow: 'data', docs: 'documents',
  },
}

Object.assign(STR.ar, {
  setupTitle: 'إعداد سنبلة لأول مرة', setupIntro: 'ثلاث خطوات قصيرة ويصبح سنبلة جاهزاً للعمل.', next: 'التالي', back: 'رجوع', skip: 'تخطٍّ الآن', finish: 'ابدأ استخدام سنبلة',
  stepAccount: 'حساب مدير النظام', stepAi: 'مفتاح الذكاء الاصطناعي', stepCurrency: 'العملة',
  accountHint: 'هذا الحساب يتحكم في كل شيء: الأقسام والمستخدمين والإعدادات. احفظ كلمة المرور في مكان آمن.',
  confirmPw: 'تأكيد كلمة المرور', pwMismatch: 'كلمتا المرور غير متطابقتين', pwShort: 'كلمة المرور 8 أحرف على الأقل',
  keyTitle: 'مفتاح Google Gemini', keyWhy: 'سنبلة يستخدم Google Gemini ليفهم أسئلتك ويكتب الإجابات. تحتاج مفتاحاً مجانياً من Google مرة واحدة فقط.',
  keyStep1: 'اضغط الزر بالأسفل لفتح موقع Google AI Studio.', keyStep2: 'سجّل الدخول بحساب Google (Gmail).',
  keyStep3: 'اضغط «Create API key» (إنشاء مفتاح). إن طُلب منك اختيار مشروع، اختر الموجود أو أنشئ مشروعاً جديداً.',
  keyStep4: 'انسخ المفتاح (يبدأ عادة بـ AIza) والصقه في الخانة بالأسفل، ثم اضغط «اختبار وحفظ».',
  openStudio: 'فتح Google AI Studio', keyPlaceholder: 'الصق المفتاح هنا', testSave: 'اختبار وحفظ', testing: 'جاري الاختبار…', keyOk: 'المفتاح يعمل',
  keyPrivacy: 'تنبيه خصوصية: في الخطة المجانية قد تستخدم Google البيانات المرسلة لتحسين خدماتها. لبيانات العملاء الحقيقية يُنصح بتفعيل الفوترة (Billing) على المشروع في Google AI Studio.',
  keyLater: 'يمكنك إضافة المفتاح لاحقاً من الإعدادات ← الذكاء الاصطناعي.',
  err_invalid_key: 'المفتاح غير صحيح أو غير مفعّل. تأكد أنك نسخته كاملاً.', err_bad_model: 'اسم النموذج غير متاح لهذا المفتاح.', err_offline: 'لا يوجد اتصال بالإنترنت أو تعذّر الوصول إلى Google. تحقق من الاتصال وأعد المحاولة.', err_error: 'حدث خطأ من Google، أعد المحاولة بعد قليل.',
  err_last_department: 'لا بد أن يبقى قسم واحد مفعّل على الأقل.', err_name_required: 'اكتب اسم القسم.',
  tabGeneral: 'عام', tabAi: 'الذكاء الاصطناعي', tabDepts: 'الأقسام', tabUsers: 'المستخدمون',
  aiConnected: 'متصل', aiNotConnected: 'غير متصل', currentKey: 'المفتاح الحالي', changeKey: 'تغيير المفتاح', addKey: 'إضافة المفتاح', advanced: 'إعدادات متقدمة', modelHint: 'اتركه كما هو ما لم تطلب منك Google نموذجاً آخر.', saveModel: 'حفظ النموذج',
  addDept: 'إضافة قسم', editDept: 'تعديل القسم', deptNameAr: 'اسم القسم بالعربية', deptNameEn: 'اسم القسم بالإنجليزية', deptDescAr: 'وصف مختصر (عربي)', deptDescEn: 'وصف مختصر (إنجليزي)',
  icon: 'الأيقونة', startersAr: 'أسئلة مقترحة بالعربية (سؤال في كل سطر)', startersEn: 'أسئلة مقترحة بالإنجليزية (سؤال في كل سطر)', enabled: 'مفعّل', disabled: 'موقوف',
  moveUp: 'تحريك لأعلى', moveDown: 'تحريك لأسفل', deptDeleteQ: 'حذف هذا القسم نهائياً؟', deptDeleteInfo: 'سيتم حذف {files} ملف و{chats} محادثة. مديرو هذا القسم ({users}) لن يروا أي قسم حتى تربطهم بقسم آخر. الأفضل غالباً هو إيقاف القسم بدلاً من حذفه.',
  confirmDelete: 'نعم، احذف', deptsHint: 'القسم الموقوف يختفي من الشاشة الرئيسية ولكن ملفاته ومحادثاته تبقى محفوظة.', autoKpis: 'المؤشرات تُستنتج تلقائياً من أعمدة ملفاتك.',
  fileCount: 'ملفات', chatCount: 'محادثات', users: 'المستخدمون', resetPw: 'تعيين كلمة مرور جديدة', you: 'أنت', userDeleteQ: 'حذف هذا المستخدم ومحادثاته؟', noDept: 'بدون قسم',
  askAdmin: 'اطلب من مدير النظام إضافة المفتاح.', noDepartments: 'لا توجد أقسام متاحة لحسابك. تواصل مع مدير النظام.',
})
Object.assign(STR.en, {
  setupTitle: 'Set up Sanbula', setupIntro: 'Three short steps and Sanbula is ready.', next: 'Next', back: 'Back', skip: 'Skip for now', finish: 'Start using Sanbula',
  stepAccount: 'Admin account', stepAi: 'AI key', stepCurrency: 'Currency',
  accountHint: 'This account controls everything: departments, users and settings. Keep the password somewhere safe.',
  confirmPw: 'Confirm password', pwMismatch: 'Passwords do not match', pwShort: 'At least 8 characters',
  keyTitle: 'Google Gemini key', keyWhy: 'Sanbula uses Google Gemini to understand your questions and write answers. You need a free key from Google, once.',
  keyStep1: 'Click the button below to open Google AI Studio.', keyStep2: 'Sign in with a Google (Gmail) account.',
  keyStep3: 'Click "Create API key". If asked to pick a project, choose the existing one or create a new one.',
  keyStep4: 'Copy the key (it usually starts with AIza), paste it in the box below and click "Test & save".',
  openStudio: 'Open Google AI Studio', keyPlaceholder: 'Paste the key here', testSave: 'Test & save', testing: 'Testing…', keyOk: 'The key works',
  keyPrivacy: 'Privacy note: on the free plan Google may use the data it receives to improve its services. For real customer data, turn on billing for the project in Google AI Studio.',
  keyLater: 'You can add the key later in Settings → AI.',
  err_invalid_key: 'The key is wrong or not active. Make sure you copied all of it.', err_bad_model: 'This model name is not available for the key.', err_offline: 'No internet connection, or Google could not be reached. Check the connection and retry.', err_error: 'Google returned an error. Try again in a moment.',
  err_last_department: 'At least one department must stay enabled.', err_name_required: 'Type the department name.',
  tabGeneral: 'General', tabAi: 'AI', tabDepts: 'Departments', tabUsers: 'Users',
  aiConnected: 'Connected', aiNotConnected: 'Not connected', currentKey: 'Current key', changeKey: 'Change key', addKey: 'Add the key', advanced: 'Advanced', modelHint: 'Leave it as is unless Google asks you to use another model.', saveModel: 'Save model',
  addDept: 'Add department', editDept: 'Edit department', deptNameAr: 'Name in Arabic', deptNameEn: 'Name in English', deptDescAr: 'Short description (Arabic)', deptDescEn: 'Short description (English)',
  icon: 'Icon', startersAr: 'Suggested questions in Arabic (one per line)', startersEn: 'Suggested questions in English (one per line)', enabled: 'On', disabled: 'Off',
  moveUp: 'Move up', moveDown: 'Move down', deptDeleteQ: 'Delete this department for good?', deptDeleteInfo: '{files} files and {chats} chats will be deleted. Its managers ({users}) will see no department until you assign them another one. Turning the department off is usually better.',
  confirmDelete: 'Yes, delete', deptsHint: 'A department that is off disappears from the main screen, but its files and chats are kept.', autoKpis: 'Indicators are detected automatically from your files\' columns.',
  fileCount: 'files', chatCount: 'chats', users: 'Users', resetPw: 'Set a new password', you: 'you', userDeleteQ: 'Delete this user and their chats?', noDept: 'No department',
  askAdmin: 'Ask the system admin to add the key.', noDepartments: 'No department is available for your account. Contact the system admin.',
})

export const I18n = createContext({ lang: 'ar', t: (k) => k })
export const useI18n = () => useContext(I18n)

export function fmtNum(n, lang, opts = {}) {
  if (n === null || n === undefined || Number.isNaN(n)) return '—'
  const loc = lang === 'ar' ? 'ar-EG-u-nu-latn' : 'en-US'
  const abs = Math.abs(n)
  return new Intl.NumberFormat(loc, abs >= 100000 ? { notation: 'compact', maximumFractionDigits: 1, ...opts } : { maximumFractionDigits: abs < 10 ? 2 : 1, ...opts }).format(n)
}
