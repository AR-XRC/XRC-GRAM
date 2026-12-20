# XRC GRAM

نسخة تيليجرام أندرويد معدلة باسم **XRC GRAM** فقط، تُبنى على GitHub Actions
من سورس Telegram Android الرسمي المفتوح (DrKLO/Telegram، إصدار 13.4.6،
كوميت `4a0740dc2a41e53bbb563eee9dafdcf3999bb8d7`) مع باتشات XRC GRAM في
مجلد `xrc/`. التطبيق يثبّت بجانب التيليجرام الرسمي (`com.xrc.gram`،
نسخة debug: `com.xrc.gram.beta`) وبدون روت.

الألوان: أزرق زجاجي iOS Glass مستوحى من MRTelegram. مرجع استايل iOS:
MRTelegram بصريًا وسلوكيًا فقط — لا يُنسخ كودها ولا أصولها ولا ملف APK
الخاص بها. لا Local Premium ولا فتح مزايا مدفوعة.

مزايا XRC GRAM في البناء (`xrc/patch_features.py`): حفظ/نسخ/تحويل
المحتوى المقيد محليًا، رؤية الرسائل المحذوفة بعد وصولها مع علامة
«محذوفة»، شريط تبويبات سفلي بترتيب MRTelegram
(Chats/Contacts/Settings/Profile + بحث، بدون News وبدون Calls)،
حد 10 حسابات، تسجيل دخول بتوكن بوت وبرمز QR من شاشة إضافة حساب،
وشاشة «XRCGram settings» بمفاتيح المزايا.

## البناء

Workflow ‏`.github/workflows/build.yml` يعمل عند الدفع إلى `main` في
`xrc/**` أو يدويًا من تبويب Actions، وينتج APK debug لمعمارية arm64-v8a
كـartifact وكـRelease بوسم `xrc-gram-debug`.

## أسرار لازمة لتشغيل تسجيل الدخول

لا توجد أي مفاتيح API في هذا الريبو، ولا تُستخدم مفاتيح رسمية. ليعمل
تسجيل الدخول، يضيف مالك الحساب مفاتيحه الخاصة من
[my.telegram.org](https://my.telegram.org) كأسرار GitHub Actions بنفسه
(Settings → Secrets and variables → Actions):

- `TG_API_ID`
- `TG_API_HASH`

بدونهما يتبنى التطبيق لكن تسجيل الدخول لا يعمل. لا ترسل الـ`api_hash`
في المحادثات.

إشعارات FCM تحتاج مشروع Firebase حقيقيًا خاصًا بالمالك لحزم
`com.xrc.gram` و`.beta` و`.web`؛ البناء التجريبي يستخدم
`google-services.json` وهميًا فلا تعمل الإشعارات بعد.

## الترخيص والنسب

مبني على Telegram Android الرسمي المرخّص GPL-2.0-or-later؛ باتشات
XRC GRAM في هذا الريبو تحت نفس الترخيص، والسورس الكامل لأي APK موزع
هو هذا الريبو + كوميت upstream المثبّت أعلاه. XRC GRAM مشروع مستقل
غير تابع لشركة Telegram ولا يستخدم اسمها أو شعارها اسمًا للتطبيق.

التوثيق: [xrc/docs/STATUS.md](docs/STATUS.md) و
[xrc/docs/MRTELEGRAM-REFERENCE.md](docs/MRTELEGRAM-REFERENCE.md).
