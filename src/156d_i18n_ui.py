# ---------- فاز 15: ترجمه‌ی fa برچسب‌های جدید (R7؛ setdefault تا ترجمه‌ی قبلی عوض نشود) ----------
for _k, _v in {
    "Interface": "رابط", "Simple": "ساده", "Advanced": "پیشرفته", "Advanced mode": "حالت پیشرفته",
    # Y4: دکمه‌ی Connect
    "Connect": "اتصال", "Disconnect": "قطع اتصال", "Connecting...": "در حال اتصال...",
    # Y5/Y6/Y7: رفعش کن، خلاصه‌ی Diagnose، Quick check
    "Fix it": "رفعش کن", "Run as Administrator": "اجرا با Administrator", "Get core": "گرفتن هسته",
    "Turn on core": "روشن کردن هسته", "Restore internet": "برگرداندن اینترنت", "Test accounts again": "تست دوباره‌ی اکانت‌ها",
    "Next healthy account": "اکانت سالم بعدی", "Go direct": "اجرای مستقیم", "Test again": "تست دوباره",
    "Details": "جزئیات", "Copy report": "کپی گزارش", "Quick check": "چک اولیه", "Administrator": "Administrator",
    "Core": "هسته", "Internet": "اینترنت", "Other VPN / proxy": "VPN / پروکسی دیگر", "Ignore": "نادیده بگیر",
    "Turn off system proxy": "خاموش کردن پروکسی سیستمی", "Continue anyway": "با همین ادامه بده",
    # Y16: سلامت اکانت
    "Health": "سلامت", "Healthy": "سالم", "Leak": "نشت", "Suspicious": "مشکوک", "Unstable": "ناپایدار",
    "Dead": "مرده", "Unknown": "نامشخص",
    "Exit IP is your real IP: this account does not hide you": "IP خروجی همان IP واقعی شماست: این اکانت شما را پنهان نمی‌کند",
    "The last test failed: no response through this account": "آخرین تست شکست خورد: از این اکانت جوابی نمی‌آید",
    "Exit IP is in the same network as your real IP": "IP خروجی در همان شبکه‌ی IP واقعی شماست",
    "Exit country is Iran": "کشور خروجی ایران است",
    "Exit DNS is in Iran": "DNS خروجی در ایران است",
    "Account health": "سلامت اکانت", "Failed tests limit (%)": "حد تست‌های ناموفق (%)",
    "Delay swing limit (%)": "حد نوسان delay (%)", "Minimum tests": "حداقل تعداد تست",
    "Exit country differs from the location you set": "کشور خروجی با لوکیشنی که خودتان ذخیره کرده‌اید فرق دارد",
    "{} of the last {} delay tests failed": "{} از {} تست delay آخر ناموفق بود",
    "Delay swings a lot ({} to {} ms)": "delay خیلی نوسان دارد ({} تا {} میلی‌ثانیه)",
    "Not tested yet": "هنوز تست نشده",
    "Exit IP not checked yet: run Info or Full test": "IP خروجی هنوز بررسی نشده: Info یا Full test را بزنید",
    "Your real IP is not known yet, so the exit IP cannot be compared": "IP واقعی شما هنوز معلوم نیست، پس IP خروجی قابل مقایسه نیست",
    "Exit IP differs from your real IP and recent tests are stable": "IP خروجی با IP واقعی شما فرق دارد و تست‌های اخیر پایدارند",
    # Y8: جستجو و Reset در Settings
    "Search settings": "جستجو در تنظیمات", "Nothing found": "چیزی پیدا نشد",
    "What is this column?": "این ستون چیست؟",
    "Reset tab to default...": "برگرداندن این تب به پیش‌فرض...", "Reset to default": "برگرداندن به پیش‌فرض",
    # Y11: Presets
    "Presets": "پروفایل‌ها", "All direct": "همه مستقیم", "All default account": "همه با اکانت پیش‌فرض",
    "Save current as preset...": "ذخیره‌ی وضعیت فعلی به‌عنوان پروفایل...", "Rename preset": "تغییر نام پروفایل",
    "Delete preset": "حذف پروفایل", "Preset name": "اسم پروفایل",
    # Y12: IP این برنامه
    "This app's IP": "IP این برنامه", "IP check...": "بررسی IP...",
    # Y14: نوتیف‌های ادغام‌شده
    "Show info messages (merged)": "نمایش پیام‌های اطلاعی (ادغام‌شده)",
    # N1: منوی راست‌کلیک Mini
    "Lock (always visible)": "قفل (همیشه دیده شود)", "Mini settings": "تنظیمات Mini",
    # U1: دکمه‌ی پروکسی سیستم در Mini
    "System proxy ON \u25be": "پروکسی سیستم روشن \u25be", "System proxy OFF \u25be": "پروکسی سیستم خاموش \u25be",
    # U6: پرسش موقع بستن
    "Close AppRoute? In the tray the tunnel stays on.": "برنامه بسته شود؟ در کنار ساعت، تونل روشن می‌ماند.",
    "Remember my choice": "انتخابم را به خاطر بسپار",
    "Change it later in Settings > General.": "بعدا از تنظیمات، بخش عمومی عوضش کنید.",
    "When closing the window": "موقع بستن پنجره", "Ask every time": "هر بار بپرس",
    "Hide to tray": "رفتن به کنار ساعت", "Exit the program": "خروج از برنامه",
    # U5: افزودن
    "More options \u25be": "گزینه‌های بیشتر \u25be", "Fewer options \u25b4": "گزینه‌های کمتر \u25b4",
    "Custom command...": "دستور دلخواه...",
    # ریستور از shortcuts.json
    "Import zip / json...": "وارد کردن zip / json...",
    # فاز XR
    "Xray core needed (Tunnel tab > Core)": "هسته‌ی دوم لازم است (برگه‌ی تونل، بخش هسته)",
    "Xray core needed": "هسته‌ی دوم لازم است", "Reality failed": "تأیید هویت سرور ناموفق",
    "TLS error": "خطای رمزنگاری", "Auth failed": "ورود رد شد", "Core error": "خطای هسته",
    "Core": "هسته", "Download Xray": "دانلود هسته‌ی دوم", "Select Xray zip/exe...": "انتخاب فایل هسته‌ی دوم...",
    "Xray core: {0}    Tested version: {1}": "هسته‌ی دوم: {0}    نسخه‌ی آزموده: {1}",
    "transport '{0}' is not supported by the Xray core": "هسته‌ی دوم این روش انتقال را پشتیبانی نمی‌کند: {0}",
    "xhttp extra is not valid JSON": "تنظیم اضافه‌ی این اکانت معتبر نیست",
    "• Two tunnel cores work together; the right one is chosen automatically for each account.": "• دو هسته‌ی تونل کنار هم کار می‌کنند و برای هر اکانت هسته‌ی مناسب خودکار انتخاب می‌شود.",
    "• If a test says a second core is needed, install it from the Tunnel tab, Core section.": "• اگر تست گفت هسته‌ی دوم لازم است، آن را از برگه‌ی تونل، بخش هسته نصب کنید.",
    "This account has no encryption; the server must use TLS or Reality": "این اکانت رمزنگاری ندارد؛ سرور باید از اتصال رمزشده استفاده کند.",
    "mKCP header obfuscation is not supported yet": "پنهان‌سازی سرآیند این روش هنوز پشتیبانی نمی‌شود",
    "Xray no longer supports Allow insecure": "هسته‌ی دوم اتصال ناامن را دیگر پشتیبانی نمی‌کند",
    "xhttp, kcp and VLESS encryption run with the Xray core (Tunnel tab > Core).": "این روش‌های انتقال با هسته‌ی دوم اجرا می‌شوند (برگه‌ی تونل، بخش هسته).",
    "The installed tunnel core ({0}) is old and may fail to connect to newer servers. Update it to {1} now?": "هسته‌ی نصب‌شده ({0}) قدیمی است و ممکن است به سرورهای جدید وصل نشود. الان به نسخه‌ی {1} به‌روز شود؟",
}.items():
    FA_UI.setdefault(_k, _v)
FA_UI.setdefault("Other accounts", "اکانت‌های دیگر")
FA_UI.setdefault("Columns", "ستون‌ها")
FA_UI.setdefault("Diagnose", "عیب‌یابی")
FA_UI.setdefault("The connection stays on because System tunnel, System proxy or a program restriction is active. Turn them off first, then disconnect.",
                 "اتصال روشن می‌ماند چون تونل کل سیستم، پروکسی سیستم یا محدودیت یک برنامه فعال است. اول آن‌ها را خاموش کنید، بعد اتصال را قطع کنید.")
FA_UI.setdefault("These programs are running on the tunnel:\n\n{0}\n\nIf you disconnect, they lose the VPN and their internet is blocked until you connect again or close them. Disconnect?",
                 "این برنامه‌ها همین الان روی تونل در حال اجرا هستند:\n\n{0}\n\nبا قطع اتصال، از تونل خارج می‌شوند و تا وصل شدن دوباره یا بستن آن‌ها اینترنت ندارند. اتصال قطع شود؟")
FA_UI.setdefault("Some programs are still running ({0} on the tunnel).", "هنوز چند برنامه باز است ({0} برنامه روی تونل).")
FA_UI.setdefault("Program", "برنامه")
FA_UI.setdefault("Connection", "اتصال")
FA_UI.setdefault("Tunnel: {0}", "تونل: {0}")
FA_UI.setdefault("Not on the tunnel", "خارج از تونل")
FA_UI.setdefault("Close all: the programs are closed (timers start).\nLeave open: only the manager closes; tunneled programs then connect directly, and \"tunnel only\" ones stay without internet.",
                 "بستن همه: برنامه‌ها بسته می‌شوند (زمان‌سنج‌ها شروع می‌شوند).\nباز بمانند: فقط همین مدیر بسته می‌شود؛ برنامه‌های تونلی بعد از آن مستقیم وصل می‌شوند و برنامه‌های «فقط تونل» بدون اینترنت می‌مانند.")
FA_UI.setdefault("Close all programs", "بستن همه‌ی برنامه‌ها")
FA_UI.setdefault("Leave them open", "باز بمانند")
FA_UI.setdefault("AppRoute itself cannot be added to its own list.", "خود این برنامه را نمی‌شود به فهرست خودش اضافه کرد.")
# عنوان پنجره‌ها و منوهایی که ترجمه نداشتند
for _k, _v in (
    ("AI questions", "سؤال‌های هوش مصنوعی"),
    ("Record shortcut", "ثبت میان‌بر"),
    ("AI history", "تاریخچه‌ی هوش مصنوعی"),
    ("Export backup", "گرفتن پشتیبان"),
    ("Restore backup", "بازگردانی پشتیبان"),
    ("Speed test (download)", "تست سرعت (دانلود)"),
    ("Info (exit IP / country / ISP / DNS)", "مشخصات (IP خروجی / کشور / شرکت اینترنتی / DNS)"),
    ("Remove dead (timeouts)...", "حذف اکانت‌های مرده (بدون جواب)..."),
    ("Routing rule", "قانون مسیریابی"),
    ("Rule set", "مجموعه‌قانون"),
    ("Paste accounts", "چسباندن اکانت‌ها"),
    ("Auto groups (fastest)", "گروه‌های خودکار (سریع‌ترین)"),
    ("Path: {0}\nInstalled: {1}    Tested version: {2}", "مسیر: {0}\nنصب‌شده: {1}    نسخه‌ی تست‌شده: {2}"),
    ("Core: {0}  v{1}", "هسته: {0}  نسخه‌ی {1}"),
    ("Private (don't save history)", "خصوصی (تاریخچه ذخیره نشود)"),
    ("Failover settings", "تنظیمات جابه‌جایی خودکار"),
    ("Failover status", "وضعیت جابه‌جایی خودکار"),
    ("Enabled (switch automatically)", "فعال (تعویض خودکار)"),
    ("Traffic limits", "سقف‌های مصرف"),
    ("Add limit", "افزودن سقف"),
):
    FA_UI.setdefault(_k, _v)
# Help: بخش هوش مصنوعی (330)
for _k, _v in (
    ("Capturing text and asking the AI", "گرفتن متن و پرسیدن از هوش مصنوعی"),
    ("• In any program, select text or point at it with the mouse, then use the shortcut.", "• در هر برنامه‌ای، متن را انتخاب کنید یا موس را روی آن ببرید و میان‌بر را بزنید."),
    ("• The program takes the text and sends it with your question to the AI service. The answer appears in a small panel.", "• برنامه متن را می‌گیرد و همراه سؤال برای سرویس هوش مصنوعی می‌فرستد. پاسخ در یک پنل کوچک نشان داده می‌شود."),
    ("• If there is a picture under the mouse, the picture is sent.", "• اگر زیر موس تصویر باشد، عکس آن فرستاده می‌شود."),
    ("• Mouse shortcuts must be turned on. The option is in the assistant tab.", "• میان‌برهای موس باید روشن باشند. گزینه‌ی آن در تب دستیار است."),
    ("• In Settings, under AI, you can change the service, the ready questions and the shortcut of each question.", "• در تنظیمات، بخش هوش مصنوعی، سرویس، سؤال‌های آماده و میان‌بر هر سؤال را تغییر دهید."),
    ("• History keeps earlier answers. In private mode nothing is saved.", "• تاریخچه پاسخ‌های قبلی را نگه می‌دارد. با «حالت خصوصی» چیزی ذخیره نمی‌شود."),
    ("• Shortcuts do not work in programs on the excluded list.", "• در فهرست برنامه‌های مستثنا، میان‌برها کار نمی‌کنند."),
    ("• The text or picture is sent outside your computer. Do not select passwords or confidential information.", "• متن یا عکس به بیرون از کامپیوتر فرستاده می‌شود. رمز و اطلاعات محرمانه را انتخاب نکنید."),
    ("Open the question list:", "باز کردن فهرست سؤال‌ها:"),
    ("Plain explanation of the text:", "توضیح روان متن:"),
):
    FA_UI.setdefault(_k, _v)
# Mini: پنجره‌ی «باز شود؟» بعد از تک‌کلیک
FA_UI.setdefault("Open", "باز کن")
FA_UI.setdefault("Open \"{0}\"?", "«{0}» باز شود؟")
# خطاهای کانفیگ وایرگارد
FA_UI.setdefault("Incomplete WireGuard config (PrivateKey, Address, PublicKey and Endpoint are required)",
                 "کانفیگ وایرگارد ناقص است (کلید خصوصی، آدرس داخلی، کلید عمومی و نشانی سرور لازم است)")
FA_UI.setdefault("This is an AmneziaWG config, which is not supported",
                 "این کانفیگ از نوع آمنزیا است و پشتیبانی نمی‌شود")
# FA3: متن کامل پنجره‌ی «تغییرات جدید» (متن انگلیسی: CHANGES_TEXT در 330؛ هر تغییر آن این‌جا هم بیاید)
FA_UI.setdefault("CHANGES_TEXT", """تغییرات جدید

نسخه‌ی 2.2
• اضافه شد: هسته‌ی دوم در کنار هسته‌ی اصلی، برای پروتکل‌های تازه‌تر؛ برای هر اکانت می‌شود هسته را خودکار یا دستی انتخاب کرد. هسته‌ی اصلی هم به‌روز شد.
• تست ناموفق دلیلش را نشان می‌دهد؛ اکانت‌ها در منوها بر اساس نتیجه‌ی تست مرتب و بر اساس اشتراک دسته‌بندی شده‌اند.
• پنجره‌ی افزودن و ویرایش ساده‌تر شد؛ تغییر نام با کلیک روی نام؛ پیمایش در پنجره‌های بلند.
• نوار کوچک: نمودار سرعت، نشانگر اتصال و دکمه‌ی پروکسی سیستم. خلاصه‌ی مسیرها در زبانه‌ی ترافیک. آیکون‌های تازه.
• هر قانون مسیریابی می‌تواند روی برنامه‌های تونل‌شده، برنامه‌های انتخابی یا کل سیستم اعمال شود؛ چند قانون آماده هم اضافه شد.

نسخه‌ی 2.1
• رفع شد: وقتی مرورگر از داخل برنامه باز می‌شد، حساب‌های گوگل خارج‌شده به نظر می‌رسیدند. حالا مرورگرها با دسترسی عادی کاربر باز می‌شوند.

تونل
• هسته‌ی تونل داخل خود برنامه است (کارت شبکه‌ی مجازی، مسیر جدا برای هر برنامه، قفل اینترنت، بررسی و عیب‌یابی).
• تونل کل سیستم (مسیر نهایی همان اکانت یا گروه انتخابی) و پروکسی سیستم.
• گروه خودکار با جایگزینی هنگام خرابی، سنجش دوره‌ای تأخیر اکانت‌های فعال و هشدار حجم اشتراک.
• زبانه‌ی نقشه با نشانگر جای شما، ستون موقعیت، ترافیک هر برنامه و محدودیت‌ها.
• گزینه‌ی استفاده از پروکسی برای هر برنامه (در ویرایش): برنامه علاوه بر قانون تونل، یک پروکسی محلی روی درگاه مخصوص خودش می‌گیرد که به اکانت خودش وصل است.

برنامه‌ها و نوار کوچک
• نوار کوچک در چهار لبه (جای خالی نوار را به هر لبه یا نمایشگر بکشید تا همان‌جا بچسبد؛ رزرو جا، روی پنجره‌ها یا پنهان خودکار): یک کلیک انتخاب و جزئیات، دو کلیک اجرا، لغزنده‌ی کول‌داون روی کاشی‌ها و زبانه‌های برنامه‌ها، تونل، ترافیک و هوش مصنوعی.
• میان‌برهای ویژه (پروفایل مرورگر)، مرتب‌سازی و چیدمان، برچسب‌ها، ویرایش گروهی و برگرداندن تغییر.

هوش مصنوعی و ابزارها
• پنجره‌ی شناور هوش مصنوعی با امکان کم و زیاد کردن متن انتخاب‌شده، تاریخچه، پر کردن فرم و جمله‌های ذخیره‌شده.
• کلیدهای میان‌بر (سراسری و برای هر برنامه)، اجرا از خط فرمان، قفل اختیاری برنامه، پشتیبان‌گیری و بازیابی (با امکان رمزگذاری).

ظاهر
• پوسته‌ی تیره به‌طور پیش‌فرض، رنگ اصلی دلخواه، افکت‌ها (روشن، کم، خاموش)، رابط فارسی و راهنمای راه‌اندازی.
• یک پنجره‌ی تنظیمات زبانه‌دار (منوی گزینه‌ها): عمومی، تونل و شبکه، هوش مصنوعی و کلیدهای میان‌بر، پشتیبان و به‌روزرسانی.
• پنجره‌ی اصلی ساده‌تر: دکمه‌های روزمره در نوار ماند و بقیه به منوها و راست‌کلیک رفت.

ساده‌تر برای کاربران تازه
• دکمه‌ی اتصال و قطع (زبانه‌ی برنامه‌ها و نوار کوچک): لینک را از حافظه‌ی موقت اضافه می‌کند، سریع‌ترین اکانت سالم را برمی‌دارد و هسته را روشن می‌کند.
• حالت ساده و پیشرفته (تنظیمات، عمومی): حالت ساده فقط برنامه‌ها، دکمه‌ی اتصال و چراغ وضعیت را نشان می‌دهد. تعویض حالت هیچ قفل، محافظت یا تنظیم ذخیره‌شده‌ای را خاموش نمی‌کند.
• سه مسیر روشن برای هر برنامه: تونل (یک اکانت)، مستقیم، بهترین خودکار. «اکانت پیش‌فرض» همان اکانت ستاره‌دار است. آزاد، محافظت‌شده و رها کردن در حالت پیشرفته مانده‌اند.
• چک اولیه (در یک پنجره) و دکمه‌های «رفعش کن» با جمله‌های ساده؛ عیب‌یابی و بررسی با یک خلاصه‌ی کوتاه شروع می‌شوند.
• مسیرهای آماده (زبانه‌ی برنامه‌ها، نوار کوچک و سینی): با یک کلیک مسیر همه‌ی برنامه‌ها تنظیم می‌شود؛ می‌توانید مسیر خودتان را ذخیره کنید.
• ستون سلامت برای اکانت‌ها، نشانی اینترنتی هر برنامه در راست‌کلیک، اعلان‌های ادغام‌شده، راهنمای کنار گزینه‌ها و سرستون‌ها، جست‌وجو در تنظیمات و بازنشانی هر زبانه.
""")
# پرسش‌های افزودن برنامه و بستن ناکامل
FA_UI.setdefault("When adding a program", "هنگام افزودن برنامه")
FA_UI.setdefault("Cooldown", "کول‌داون")
FA_UI.setdefault("Ask whether to use the tunnel", "پرسیدن استفاده از تونل")
FA_UI.setdefault("Ask whether to have a cooldown", "پرسیدن داشتن کول‌داون")
FA_UI.setdefault("Unchecked: no question; the program uses the default route and the default cooldown.",
                 "اگر تیک نداشته باشد سؤالی پرسیده نمی‌شود و برنامه مسیر پیش‌فرض و کول‌داون پیش‌فرض را دارد.")
FA_UI.setdefault("Should {0} have a cooldown after closing?\n\nYes = {1} hours (can be changed in Edit)\nNo = no cooldown",
                 "{0} بعد از بسته شدن کول‌داون داشته باشد؟\n\nبله = {1} ساعت (در ویرایش قابل تغییر است)\nخیر = بدون کول‌داون")
FA_UI.setdefault("\"{0}\" was not fully closed. Still running: {1}", "«{0}» کامل بسته نشد. هنوز اجرا می‌شود: {1}")
FA_UI.setdefault("\"{0}\" was not fully closed. Still running: {1}\n\nCount it as closed anyway and start its cooldown (if it has one)?",
                 "«{0}» کامل بسته نشد. هنوز اجرا می‌شود: {1}\n\nبا این حال بسته‌شده حساب شود و کول‌داون آن (اگر دارد) شروع شود؟")
# RL: قانون‌های مسیریابی با محدوده‌ی اعمال
FA_UI.setdefault('Apply to', 'اعمال روی')
FA_UI.setdefault('Tunneled programs', 'برنامه‌های تونل‌شده')
FA_UI.setdefault('Selected programs', 'برنامه‌های انتخابی')
FA_UI.setdefault('Whole system', 'کل سیستم')
FA_UI.setdefault('No program (rule is off)', 'بدون برنامه (قانون خاموش است)')
FA_UI.setdefault('Select at least one program.', 'دست‌کم یک برنامه انتخاب کنید.')
FA_UI.setdefault('These items share the same exe, so the rule also affects them: {0}\nContinue?',
                 'این موارد فایل اجرایی مشترک دارند، پس قانون روی آن‌ها هم اثر می‌گذارد: {0}\nادامه می‌دهید؟')
FA_UI.setdefault('Invalid rule scope: {0}', 'محدوده‌ی قانون نامعتبر است: {0}')
FA_UI.setdefault('A proxy rule has no usable account; the traffic it matches is blocked',
                 'یک قانون تونل اکانت قابل‌استفاده‌ای ندارد؛ ترافیک مربوط به آن بسته می‌شود')
FA_UI.setdefault('Ready rules', 'قانون‌های آماده')
FA_UI.setdefault('Block Windows Update', 'بستن به‌روزرسانی ویندوز')
FA_UI.setdefault('Instagram without photos/videos', 'اینستاگرام بدون عکس و ویدیو')
FA_UI.setdefault('.ir sites direct', 'سایت‌های ایرانی مستقیم')
FA_UI.setdefault('Also stops Store and Edge downloads', 'دانلودهای فروشگاه و مرورگر ویندوز را هم می‌بندد')
FA_UI.setdefault('Unverified; also blocks Facebook photos', 'تأییدنشده؛ عکس‌های فیسبوک را هم می‌بندد')
FA_UI.setdefault('Iranian sites', 'سایت‌های ایرانی')
FA_UI.setdefault('Block ads and trackers', 'بستن تبلیغ‌ها و ردیاب‌ها')
FA_UI.setdefault('Common ad domains only', 'فقط دامنه‌های پرکاربرد تبلیغ')
FA_UI.setdefault('Block Windows telemetry', 'بستن ارسال داده‌های ویندوز')
FA_UI.setdefault('Diagnostic data and error reports', 'داده‌های عیب‌یابی و گزارش خطا')
FA_UI.setdefault('YouTube through tunnel', 'یوتیوب از تونل')
FA_UI.setdefault('Video sites', 'سایت‌های ویدیو')
FA_UI.setdefault('Social networks through tunnel', 'شبکه‌های اجتماعی از تونل')
FA_UI.setdefault('Social sites', 'سایت‌های اجتماعی')
FA_UI.setdefault('Telegram app through tunnel', 'برنامه‌ی تلگرام از تونل')
FA_UI.setdefault('Official Telegram addresses', 'آدرس‌های رسمی تلگرام')
FA_UI.setdefault('AI services through tunnel', 'سرویس‌های هوش مصنوعی از تونل')
FA_UI.setdefault('AI sites', 'سایت‌های هوش مصنوعی')
FA_UI.setdefault('Steam downloads direct', 'دانلودهای استیم مستقیم')
FA_UI.setdefault('Saves tunnel traffic', 'مصرف حجم تونل را کم می‌کند')
FA_UI.setdefault('Rules apply in order (top = higher priority). "Apply to" picks which traffic a rule matches. proxy = through the program\'s account (other traffic: the System tunnel or default account), direct = direct, block = cut. Double-click = edit.',
                 'قانون‌ها به ترتیب اعمال می‌شوند (بالاتر = اولویت بیشتر). «اعمال روی» مشخص می‌کند قانون روی کدام ترافیک اثر دارد. تونل = از اکانت همان برنامه (ترافیک دیگر: اکانت تونل کل سیستم یا اکانت پیش‌فرض)، مستقیم = بدون تونل، بستن = قطع. دابل‌کلیک = ویرایش.')
FA_UI.setdefault('Without the core the internet is cut', 'بدون هسته اینترنت قطع می‌شود')
FA_UI.setdefault('System tunnel', 'تونل کل سیستم')
FA_UI.setdefault('Turns the core on again', 'هسته را دوباره روشن می‌کند')
FA_UI.setdefault('System proxy', 'پروکسی سیستم')
FA_UI.setdefault('Restricted to the tunnel', 'محدود به تونل')
FA_UI.setdefault('Internet blocked', 'اینترنت مسدود است')
FA_UI.setdefault('Own proxy port: close and reopen it after stopping', 'پورت اختصاصی دارد: بعد از توقف ببند و دوباره باز کن')
FA_UI.setdefault('Running, "tunnel only" lock', 'در حال اجرا، قفل «فقط تونل»')
FA_UI.setdefault('Running on the tunnel', 'در حال اجرا روی تونل')
FA_UI.setdefault('Stop the connection', 'توقف اتصال')
FA_UI.setdefault('These keep the connection on:', 'این‌ها اتصال را روشن نگه داشته‌اند:')
FA_UI.setdefault('Program', 'برنامه')
FA_UI.setdefault('Reason', 'علت')
FA_UI.setdefault('If you stop anyway, these restrictions are removed and the programs connect directly with your real IP.', 'اگر همین حالا متوقف کنی، این محدودیت‌ها برداشته می‌شوند و برنامه‌ها مستقیم و با IP واقعی تو وصل می‌شوند.')
FA_UI.setdefault('Free them and stop', 'آزاد کن و متوقف کن')
FA_UI.setdefault('Cancel', 'لغو')
