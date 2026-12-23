# ---------- 9C.12: زبان fa/en با tr(key) (منطق بدون UI) ----------
I18N_DEFAULTS = {"lang": "en", "theme": "dark", "wizard_done": False}      # 10.9: پیش‌فرض تم = Dark
DEFAULT_SETTINGS.update(I18N_DEFAULTS)
LANGS = (("en", "English"), ("fa", "فارسی"))
THEMES = (("system", "System"), ("light", "Light"), ("dark", "Dark"))
_LANG = "en"

# هر کلید: {"en": ..., "fa": ...}. منوهای قدیمی انگلیسی می‌مانند (R7)؛ فقط متن‌های جدید/ویزارد/قفل از اینجا می‌آیند.
STRINGS = {
    "menu.hotkeys": {"en": "Hotkeys...", "fa": "میان‌برها..."},
    "menu.lock": {"en": "Lock...", "fa": "قفل..."},
    "menu.language": {"en": "Language", "fa": "زبان"},
    "menu.wizard": {"en": "Setup wizard...", "fa": "ویزارد راه‌اندازی..."},
    "lang.changed": {"en": "Language changed", "fa": "زبان عوض شد"},
    "lock.prompt": {"en": "AppRoute is locked. Enter the password:", "fa": "AppRoute قفله. رمز رو وارد کن:"},
    "lock.wrong": {"en": "Wrong password.", "fa": "رمز اشتباهه."},
    "lock.wait": {"en": "Wrong password; wait {n} s.", "fa": "رمز اشتباه بود؛ {n} ثانیه صبر کن."},
    "wiz.title": {"en": "Setup wizard", "fa": "ویزارد راه‌اندازی"},
    "wiz.step": {"en": "Step {i} of {n}", "fa": "مرحله‌ی {i} از {n}"},
    "wiz.back": {"en": "Back", "fa": "قبلی"},
    "wiz.next": {"en": "Next", "fa": "بعدی"},
    "wiz.skip": {"en": "Skip wizard", "fa": "رد کردن"},
    "wiz.finish": {"en": "Finish", "fa": "پایان"},
    "wiz.lang.t": {"en": "Language", "fa": "زبان"},
    "wiz.lang.d": {"en": "Choose the language of the wizard and new texts. Old menus stay English.",
                   "fa": "زبان ویزارد و متن‌های جدید رو انتخاب کن. منوهای قدیمی انگلیسی می‌مونن."},
    "wiz.theme.t": {"en": "Theme", "fa": "تم"},
    "wiz.theme.d": {"en": "Applied immediately; more options (accent, effects, font size) are in Options > Settings > General.",
                    "fa": "همان لحظه اعمال می‌شه؛ رنگ اصلی، افکت و اندازه‌ی فونت توی Options > Settings > General هست."},
    "wiz.ui.t": {"en": "Interface mode", "fa": "حالت رابط"},
    "wiz.ui.d": {"en": "Simple shows only Programs, the Connect button and the status light. Advanced shows everything (Tunnel, Traffic, AI, Lockdown...). You can switch any time in Settings > General; nothing is turned off when you switch.",
                 "fa": "حالت ساده فقط برنامه‌ها، دکمه‌ی Connect و نشانگر وضعیت را نشان می‌دهد؛ پیشرفته همه چیز را (Tunnel، Traffic، AI، Lockdown ...). هر وقت خواستی از Settings > General عوضش کن؛ با عوض کردن هیچ تنظیمی خاموش نمی‌شه."},
    "wiz.ui.simple": {"en": "Simple (recommended for new users)", "fa": "ساده (پیشنهادی برای شروع)"},
    "wiz.ui.adv": {"en": "Advanced (all features)", "fa": "پیشرفته (همه‌ی امکانات)"},
    "wiz.import.t": {"en": "Import tunnel accounts", "fa": "ایمپورت اکانت‌های تونل"},
    "wiz.import.d": {"en": "Paste links from the clipboard, load a file, or import v2rayN. You can skip this: later, copy a subscription link and press Connect — it adds the link, tests the accounts and connects to the fastest one.",
                     "fa": "لینک‌ها رو از کلیپ‌بورد پیست کن، از فایل بخون یا از v2rayN ایمپورت کن. می‌تونی رد کنی: بعداً لینک اشتراک رو کپی کن و Connect رو بزن — لینک اضافه، اکانت‌ها تست و به سریع‌ترین وصل می‌شه."},
    "wiz.import.clip": {"en": "From clipboard", "fa": "از کلیپ‌بورد"},
    "wiz.import.file": {"en": "From file...", "fa": "از فایل..."},
    "wiz.import.v2rayn": {"en": "From v2rayN...", "fa": "از v2rayN..."},
    "wiz.core.t": {"en": "sing-box core", "fa": "هسته‌ی sing-box"},
    "wiz.core.d": {"en": "The tunnel needs the sing-box core (and Administrator). Download or select it here.",
                   "fa": "تونل به هسته‌ی sing-box (و Administrator) نیاز داره. از اینجا دانلودش کن یا دستی انتخاب کن."},
    "wiz.core.ok": {"en": "Core installed.", "fa": "هسته نصبه."},
    "wiz.core.no": {"en": "Core not installed yet.", "fa": "هسته هنوز نصب نشده."},
    "wiz.core.btn": {"en": "Core settings...", "fa": "تنظیمات هسته..."},
    "wiz.ai.t": {"en": "AI assistant", "fa": "دستیار AI"},
    "wiz.ai.d": {"en": "AI works out of the box with the built-in router (no key needed). Add your own key or a local model in Settings > AI & Hotkeys only if you want.",
                 "fa": "AI بدون نیاز به کلید با روتر پیش‌فرض کار می‌کنه. اگه خواستی توی Settings > AI & Hotkeys کلید شخصی یا مدل لوکال بذار."},
    "wiz.ai.btn": {"en": "Open AI settings", "fa": "باز کردن تنظیمات AI"},
    "wiz.progs.t": {"en": "Programs", "fa": "برنامه‌ها"},
    "wiz.progs.d": {"en": "Add the programs you want to manage (exe / lnk / bat / url).",
                    "fa": "برنامه‌هایی که می‌خوای مدیریت کنی رو اضافه کن (exe / lnk / bat / url)."},
    "wiz.progs.btn": {"en": "Add programs...", "fa": "افزودن برنامه..."},
    "wiz.auto.t": {"en": "Start with Windows", "fa": "اجرا با ویندوز"},
    "wiz.auto.d": {"en": "Run minimized at logon (needs Administrator).", "fa": "بعد از ورود به ویندوز، مینیمایز اجرا بشه (نیاز به Administrator)."},
    "wiz.auto.chk": {"en": "Start with Windows (minimized)", "fa": "اجرا با ویندوز (مینیمایز)"},
    "wiz.account.t": {"en": "Paste your account", "fa": "اکانت را بچسبانید"},
    "wiz.account.d": {"en": "Paste a subscription link or account links (vless, vmess, ...) below, then press Add.",
                     "fa": "لینک اشتراک یا لینک اکانت (vless، vmess و ...) را در کادر زیر بچسبانید و «افزودن» را بزنید."},
    "wiz.account.add": {"en": "Add", "fa": "افزودن"},
    "wiz.account.ok": {"en": "Added. Press Next.", "fa": "اضافه شد. «بعدی» را بزنید."},
    "wiz.progs.installed": {"en": "Tick installed programs...", "fa": "انتخاب از برنامه‌های نصب‌شده..."},
    "wiz.connect.t": {"en": "Connect", "fa": "وصل شو"},
    "wiz.connect.d": {"en": "Connect tests the accounts and picks a healthy one. If something fails, press Fix it. Each program has a route: the default account, a chosen account, or Direct (no tunnel).",
                     "fa": "دکمه‌ی Connect اکانت‌ها را تست و یک اکانت سالم انتخاب می‌کند. اگر مشکلی پیش آمد «رفعش کن» را بزنید. هر برنامه یک مسیر دارد: اکانت پیش‌فرض، اکانت دلخواه، یا Direct (بدون تونل)."},
    "wiz.connect.btn": {"en": "Connect now", "fa": "همین حالا وصل شو"},
}


# ---------- 10.9c: ترجمه‌ی خودکار برچسب‌های انگلیسی رابط در حالت fa (دیکشنری + پیمایشگر در 358_app_lang.py) ----------
# کلید = متن انگلیسی برچسب (بدون نشانه‌های ابتدا/انتهای غیرحرفی مثل ▶ ＋ ... که خودکار حفظ می‌شوند)؛ مخفف‌ها (VPN, DNS, AI, API, TUN, UUID...) انگلیسی می‌مانند.
FA_UI = {
    # منوی بالا
    "Options": "گزینه‌ها", "View": "نما", "Tools": "ابزارها", "Help": "راهنما", "Appearance": "ظاهر",
    "Always on top": "همیشه روی بقیه", "Beep when a cooldown finishes": "بوق وقتی کول‌داون تمام شد",
    "Start cooldown when a program closes by itself": "شروع کول‌داون وقتی برنامه خودش بسته شد",
    "Start with Windows (minimized)": "اجرا با ویندوز (مینیمایز)", "Close button hides to tray": "دکمه‌ی بستن، برنامه را به سینی می‌برد",
    "Notify: cooldown finished": "اعلان: پایان کول‌داون", "Notify: program closed by itself": "اعلان: بسته شدن خودکار برنامه",
    "Notify: tunnel down": "اعلان: قطع تونل", "Updates & reports": "به‌روزرسانی و گزارش‌ها",
    "System": "سیستم", "Light": "روشن", "Dark": "تیره", "Accent color": "رنگ اصلی", "Effects": "افکت‌ها", "On": "روشن",
    "Reduced": "کم", "Off": "خاموش", "Font size": "اندازه‌ی فونت", "Blue": "آبی", "Teal": "فیروزه‌ای", "Green": "سبز",
    "Purple": "بنفش", "Orange": "نارنجی", "Pink": "صورتی",
    "Sort by": "مرتب‌سازی بر اساس", "Name": "نام", "Date added": "تاریخ افزودن", "Last run": "آخرین اجرا", "Status": "وضعیت",
    "Running time": "زمان اجرا", "Cooldown left": "کول‌داون باقی‌مانده", "Tag": "تگ", "Tunnel / Free": "تونل / آزاد",
    "Country": "کشور", "Target": "مقصد", "Custom": "دلخواه", "Custom  (manual order)": "دلخواه  (ترتیب دستی)",
    "Descending": "نزولی", "Filter by tag": "فیلتر با تگ", "Layout": "چیدمان", "Mini mode": "حالت مینی", "Mini options": "گزینه‌های مینی",
    "Kill all running": "بستن همه‌ی برنامه‌های در حال اجرا", "Reset all timers": "صفر کردن همه‌ی تایمرها",
    "Diagnose selected": "عیب‌یابی انتخاب‌شده", "Verify tunnel (selected)": "بررسی تونل (انتخاب‌شده)",
    "Diagnose tunnel": "عیب‌یابی تونل", "Core settings": "تنظیمات هسته", "Lockdown": "قفل شبکه",
    "Lockdown enabled": "قفل شبکه فعال", "Restore internet": "بازگرداندن اینترنت", "Verify lockdown": "بررسی قفل شبکه",
    "Remove all locks": "حذف همه‌ی قفل‌ها", "On exit: ask": "هنگام خروج: بپرس", "On exit: keep Lockdown": "هنگام خروج: قفل بماند",
    "On exit: restore internet": "هنگام خروج: اینترنت برگردد", "Active account delay": "تأخیر دوره‌ای اکانت فعال",
    "Command palette": "پالت دستورها", "Statistics": "آمار", "Backup & Restore": "پشتیبان‌گیری و بازیابی",
    "Find program": "جستجوی برنامه", "Restart as administrator": "اجرای دوباره با دسترسی ادمین",
    "Remove all old proxy firewall rules": "حذف همه‌ی قانون‌های قدیمی فایروال پروکسی", "Usage": "راهنمای استفاده", "About": "درباره",
    # تب‌ها
    "Programs": "برنامه‌ها", "Tunnel": "تونل", "Traffic": "ترافیک", "Accounts": "اکانت‌ها", "Subscriptions": "اشتراک‌ها",
    "Connections/Log": "اتصال‌ها/لاگ",
    # تب برنامه‌ها
    "Start": "شروع", "Kill": "بستن", "Reset timer": "صفر کردن تایمر", "Add": "افزودن", "Edit": "ویرایش",
    "Duplicate": "کپی", "Delete": "حذف", "Mini": "مینی",
    "Program / shortcut file": "برنامه / فایل میان‌بر", "Special shortcut... (e.g. Chrome profile)": "میان‌بر ویژه... (مثلاً پروفایل Chrome)",
    "Command / empty": "دستور / خالی",
    "Reset timers": "صفر کردن تایمرها", "Edit special": "ویرایش ویژه", "Tags": "تگ‌ها", "Bulk edit": "ویرایش گروهی",
    "Undo  (Ctrl+Z)": "واگرد  (Ctrl+Z)", "Redo  (Ctrl+Y)": "بازگردانی  (Ctrl+Y)", "Set running time": "تنظیم زمان اجرا",
    "Set cooldown left": "تنظیم کول‌داون باقی‌مانده", "Copy name": "کپی نام", "Copy target": "کپی مقصد",
    "Open file location": "باز کردن محل فایل", "Free (no tunnel)": "آزاد (بدون تونل)", "Verify tunnel": "بررسی تونل",
    "Auto run": "اجرای خودکار", "Advanced": "پیشرفته", "Create desktop shortcut": "ساخت میان‌بر روی دسکتاپ",
    "Start this program": "اجرای این برنامه", "Kill this program": "بستن این برنامه",
    "Add program / shortcut file": "افزودن برنامه / فایل میان‌بر", "Add special shortcut": "افزودن میان‌بر ویژه",
    "Add command / empty": "افزودن دستور / خالی",
    # تب تونل
    "Stop": "توقف", "Restart": "ری‌استارت", "System proxy:": "پروکسی سیستم:", "Search:": "جستجو:",
    # دیالوگ‌های عمومی
    "OK": "تأیید", "Cancel": "لغو", "Close": "بستن", "Save": "ذخیره", "Apply": "اعمال", "Yes": "بله", "No": "خیر",
    "Back": "قبلی", "Next": "بعدی", "Finish": "پایان", "Browse": "انتخاب...", "Copy": "کپی", "Paste": "چسباندن",
    "Cut": "برش", "Select all": "انتخاب همه", "Undo": "واگرد", "Redo": "بازگردانی", "Remove": "حذف", "Refresh": "تازه‌سازی",
    "Excluded apps": "برنامه‌های مستثنی", "Settings": "تنظیمات", "History": "تاریخچه", "Pin": "سنجاق", "Pinned": "سنجاق‌شده",
    # بعد از اولین untranslated.txt
    "API key": "کلید API", "Address": "آدرس", "All": "همه", "All accounts": "همه‌ی اکانت‌ها", "one by one": "یکی‌یکی",
    "Auto": "خودکار", "min": "دقیقه", "Auto groups": "گروه‌های خودکار", "Auto-hide": "مخفی شدن خودکار",
    "Backup": "پشتیبان‌گیری", "Base URL": "آدرس پایه", "Block internet": "مسدود کردن اینترنت",
    "Cancel test": "لغو تست", "Check for updates": "بررسی به‌روزرسانی", "Clear": "پاک کردن",
    "Close all": "بستن همه", "Close selected": "بستن انتخاب‌شده‌ها", "Column": "ستون", "Notes": "یادداشت",
    "Running for": "مدت اجرا", "Start in": "شروع در", "Net": "شبکه", "Compact": "فشرده",
    "near the clock, no reserve": "کنار ساعت، بدون رزرو فضا", "Connections": "اتصال‌ها",
    "Copy share link": "کپی لینک اشتراک", "Core": "هسته", "Country/IP": "کشور/IP", "Current view": "نمای فعلی",
    "filter / group": "فیلتر / گروه", "Delay": "تأخیر", "Delete profile": "حذف پروفایل", "Dock": "محل نوار",
    "bottom": "پایین", "top": "بالا", "left": "چپ", "right": "راست", "Download": "دانلود", "Duration": "مدت", "Enabled": "فعال",
    "switch automatically": "سوییچ خودکار", "Esc / X returns to": "Esc / X برمی‌گردد به", "full window": "پنجره‌ی کامل",
    "tray": "سینی", "Exit DNS": "DNS خروجی", "Expires": "انقضا", "Export": "خروجی گرفتن",
    "Export all tunnel settings": "خروجی همه‌ی تنظیمات تونل", "Failover": "جایگزینی خودکار اکانت", "Filter": "فیلتر",
    "From clipboard": "از کلیپ‌بورد", "From file": "از فایل", "Full test": "تست کامل", "all": "همه",
    "Full width": "تمام عرض", "Global mouse shortcuts": "میان‌برهای سراسری موس", "Group/Sub": "گروه/اشتراک",
    "Host": "هاست", "Icon table": "جدول آیکونی", "Icons": "آیکون‌ها", "Import tunnel settings": "ایمپورت تنظیمات تونل",
    "Info": "اطلاعات", "exit IP / country / ISP / DNS": "IP خروجی / کشور / ISP / DNS", "Invert": "معکوس",
    "LAN total": "مجموع LAN", "Large icons": "آیکون‌های بزرگ", "Last": "آخرین", "Last update": "آخرین به‌روزرسانی",
    "Level": "سطح", "Limits": "محدودیت‌ها", "Loc": "موقعیت", "Log": "لاگ", "Manual": "دستی", "Map": "نقشه",
    "Medium icons": "آیکون‌های متوسط", "Menu combo": "ترکیب منو", "Model": "مدل", "Monitor": "مانیتور", "Month": "ماه",
    "Move down": "پایین بردن", "Move up": "بالا بردن", "Network": "شبکه", "New profile": "پروفایل جدید", "None": "هیچ‌کدام",
    "Outbound": "خروجی", "Paste text": "چسباندن متن", "Path": "مسیر", "Pause": "توقف موقت", "Phrases": "جمله‌ها",
    "Private": "خصوصی", "don't save history": "تاریخچه ذخیره نشود", "Process": "پردازه", "Profile": "پروفایل",
    "Program": "برنامه", "Protocol": "پروتکل", "Provider": "ارائه‌دهنده", "Questions": "سؤال‌ها", "Real delay": "تأخیر واقعی",
    "Refresh models": "تازه‌سازی مدل‌ها", "Release": "آزاد کردن", "Remove dead": "حذف اکانت‌های مرده", "timeouts": "تایم‌اوت",
    "Reserve space": "رزرو فضا", "windows stop above the bar": "پنجره‌ها بالای نوار می‌ایستند", "Restrict program": "محدود کردن برنامه",
    "Restrict to VPN": "محدود به VPN", "Revert all to primary": "برگرداندن همه به اصلی", "Roll back to previous version": "بازگشت به نسخه‌ی قبلی",
    "Route": "مسیر", "Routing & DNS": "مسیریابی و DNS", "Rule": "قانون", "Saved phrases": "جمله‌های ذخیره‌شده", "Search": "جستجو",
    "Select": "انتخاب", "Select fastest": "انتخاب سریع‌ترین", "Selected": "انتخاب‌شده", "Send error report": "ارسال گزارش خطا",
    "Send via tunnel": "ارسال از طریق تونل", "Server": "سرور", "Session": "نشست", "Set as default": "تنظیم به‌عنوان پیش‌فرض",
    "Set location": "تنظیم موقعیت", "Show": "نمایش", "Show country flag on tunneled icons": "نمایش پرچم کشور روی آیکون‌های تونل‌شده",
    "Show names next to icons": "نمایش نام کنار آیکون‌ها", "horizontal bar": "نوار افقی", "Show time under icons": "نمایش زمان زیر آیکون‌ها",
    "Small icons": "آیکون‌های کوچک", "Sort by delay": "مرتب‌سازی بر اساس تأخیر", "Sort by speed": "مرتب‌سازی بر اساس سرعت",
    "Speed": "سرعت", "Speed Mbps": "سرعت Mbps", "Speed test": "تست سرعت", "download": "دانلود", "Subscription": "اشتراک",
    "System tunnel": "تونل کل سیستم", "OFF": "خاموش", "ON": "روشن", "TCP ping": "پینگ TCP", "Table": "جدول", "Test": "تست",
    "Test settings": "تنظیمات تست", "Today": "امروز", "Total": "مجموع", "Unblock": "رفع مسدودی", "Update & report settings": "تنظیمات به‌روزرسانی و گزارش",
    "Update all": "به‌روزرسانی همه", "Update selected": "به‌روزرسانی انتخاب‌شده", "Upload": "آپلود",
    "Used / Total": "مصرف‌شده / کل", "Via": "از طریق", "accounts": "اکانت", "row": "ردیف", "rows": "ردیف",
    # دومین untranslated.txt (باقی‌مانده‌های دیگر مخفف/نام فنی‌اند: ISP, TLS, TUN, GB, trojan, vless...)
    "Admin": "ادمین", "Best ping": "بهترین پینگ", "best ping": "بهترین پینگ", "Cooldown": "کول‌داون",
    "Default": "پیش‌فرض", "Internet": "اینترنت", "Manual proxy": "پروکسی دستی", "Port": "پورت",
    "User": "کاربر", "base": "پایه", "copy": "کپی",
    # 11.9
    "What's new": "تغییرات جدید",
    # فاز 12: پنجره‌ی Settings
    "Exit": "خروج", "Lockdown settings": "تنظیمات قفل شبکه", "Actions": "عملیات",
    "Behavior": "رفتار", "Language": "زبان", "Theme": "تم", "General": "عمومی",
    "Tunnel & Network": "تونل و شبکه", "AI & Hotkeys": "AI و میان‌برها", "Backup & Updates": "پشتیبان و به‌روزرسانی",
    "Core & routing": "هسته و مسیریابی", "App lock": "قفل برنامه", "Hotkeys": "میان‌برها",
    "AI profile": "پروفایل AI", "AI shortcuts": "میان‌برهای AI", "AI settings": "تنظیمات AI",
    "Every 1 min": "هر ۱ دقیقه", "Every 2 min": "هر ۲ دقیقه", "Every 5 min": "هر ۵ دقیقه",
    "Every 10 min": "هر ۱۰ دقیقه", "Every 30 min": "هر ۳۰ دقیقه",
    "Reset to default": "بازگشت به پیش‌فرض", "Font": "فونت",
    # V4: متن‌های وضعیت داخل سلول جدول‌ها (از fa_text موقع پر کردن سلول می‌گذرند) و برچسب‌های untranslated.txt
    "Failed": "ناموفق", "Timeout": "تایم‌اوت", "Refused": "رد شد", "DNS error": "خطای DNS",
    "Unreachable": "در دسترس نیست", "Unsupported": "پشتیبانی نمی‌شود",
    "Tunnel failed": "تونل ناموفق", "tunnel connection failed": "اتصال تونل برقرار نشد",
    "Free": "آزاد", "Blocked": "مسدود", "Guarded": "محافظت‌شده", "Direct": "مستقیم",
    "Idle": "بیکار", "Running": "در حال اجرا", "PASS": "موفق", "FAIL": "ناموفق", "INFO": "اطلاعات",
    "Detect my location": "تشخیص موقعیت من", "More": "بیشتر", "Pulse": "ضربان", "Reset view": "بازنشانی نما",
    "Ping": "پینگ", "Location": "موقعیت", "Active now": "فعال اکنون",
    # V4: خروجی audit_i18n.py (برچسب‌های literal بی‌ترجمه)
    "Rule sets": "مجموعه‌قانون‌ها", "Rules": "قانون‌ها", "(no tags yet - use Tags...)": "(هنوز تگی نیست - از «تگ‌ها...» استفاده کن)",
    "Action": "عمل", "Add preset": "افزودن پیش‌تنظیم", "Advanced: keep Lockdown when the app exits": "پیشرفته: با بستن برنامه قفل شبکه بماند",
    "All (no filter)": "همه (بدون فیلتر)", "Ask for password at start": "درخواست رمز هنگام شروع", "Browse exe": "انتخاب exe",
    "Bypass LAN / private (127.0.0.0/8, 10/8, 172.16/12, 192.168/16, ::1, fc00::/7 ...)": "عبور مستقیم LAN / شبکه‌ی خصوصی (127.0.0.0/8, 10/8, 172.16/12, 192.168/16, ::1, fc00::/7 ...)",
    "Command": "دستور", "Cooldown (h)": "کول‌داون (ساعت)", "Cooldown (hours)": "کول‌داون (ساعت)", "Copy all": "کپی همه", "Copy path": "کپی مسیر",
    "Daily backups (last 14 days)": "پشتیبان‌های روزانه (۱۴ روز اخیر)", "Desktop shortcut: Show window": "میان‌بر دسکتاپ: نمایش پنجره",
    "Detect again": "تشخیص دوباره", "Domain strategy": "استراتژی دامنه", "Enable auto update": "فعال‌سازی به‌روزرسانی خودکار",
    "Encrypt tunnel.json with Windows DPAPI": "رمزنگاری tunnel.json با Windows DPAPI", "Exit program": "خروج از برنامه",
    "Expand (full window)": "بزرگ‌کردن (پنجره‌ی کامل)", "Export CSV": "خروجی CSV", "Export zip": "خروجی zip", "Extra direct": "مستقیم اضافه",
    "Forget my location": "فراموش کردن موقعیت من", "Format": "قالب",
    "Full test is already running (press Stop full test first)": "تست کامل در حال اجراست (اول «توقف تست کامل» را بزن)",
    "Full, encrypted with a password": "کامل، رمزنگاری‌شده با رمز", "Global hotkey: show / hide this window": "میان‌بر سراسری: نمایش / مخفی کردن این پنجره",
    "Hide full IP": "مخفی کردن IP کامل", "Icon": "آیکون", "Import": "ایمپورت", "Import zip": "ایمپورت zip", "Info (IP / location)": "اطلاعات (IP / موقعیت)",
    "Keys": "کلیدها", "Local / LAN traffic stays direct (e.g. local MCP servers)": "ترافیک لوکال / LAN مستقیم می‌ماند (مثلاً سرورهای MCP لوکال)",
    "Local DNS (direct / LAN)": "DNS محلی (مستقیم / LAN)", "Local direct": "مستقیم محلی",
    "Lock after idle (minutes, 0 = never):": "قفل بعد از بیکاری (دقیقه، ۰ = هیچ‌وقت):", "Lock now  (Ctrl+L)": "قفل کن  (Ctrl+L)",
    "Lock when the window is hidden to the tray": "قفل وقتی پنجره به سینی رفت", "Merge (add only what is new)": "ادغام (فقط موارد جدید اضافه شود)",
    "Mode": "حالت", "Note": "یادداشت", "Open file": "باز کردن فایل", "Open location": "باز کردن محل", "Outbound JSON": "JSON خروجی",
    "Password": "رمز", "Phrase": "جمله", "Preview": "پیش‌نمایش",
    "Queue crash reports (nothing is sent without preview)": "صف گزارش کرش (بدون پیش‌نمایش چیزی ارسال نمی‌شود)",
    "Quit app": "خروج از برنامه", "Record": "ضبط", "Release (free)": "آزاد کردن (رها)", "Remote DNS (via tunnel)": "DNS راه‌دور (از طریق تونل)",
    "Repeat": "تکرار", "Replace (use the backup as is)": "جایگزینی (پشتیبان عیناً استفاده شود)", "Reset": "بازنشانی",
    "Reset DNS defaults": "بازگشت DNS به پیش‌فرض", "Restore selected day": "بازیابی روز انتخاب‌شده", "Restrict": "محدود کن", "Run as": "اجرا به‌عنوان",
    "Select All": "انتخاب همه", "Send (with queued reports)": "ارسال (همراه گزارش‌های صف)", "Set Direct (explicit)...": "تنظیم مستقیم (صریح)...",
    "Share link": "لینک اشتراک", "Shortcut (modifier + mouse button)": "میان‌بر (کلید کمکی + دکمه‌ی موس)",
    "Show full IP in tooltip": "نمایش IP کامل در راهنما", "Single tests": "تست‌های تکی", "Start delay (s)": "تأخیر شروع (ثانیه)",
    "Stop full test": "توقف تست کامل", "Stopping full test ...": "در حال توقف تست کامل ...", "Test all (real delay)": "تست همه (تأخیر واقعی)",
    "Test delay": "تست تأخیر", "Test run": "اجرای آزمایشی", "Text": "متن", "Trigger": "راه‌انداز", "Tunnel account": "اکانت تونل",
    "Turn off": "خاموش کردن", "Type": "نوع", "URL (https://)": "آدرس (https://)", "Unlock": "باز کردن قفل",
    "Use for selected program(s)": "استفاده برای برنامه‌ی انتخاب‌شده", "Value": "مقدار", "Without secrets": "بدون رمزها", "You": "تو",
    "clipboard": "کلیپ‌بورد", "file": "فایل", "AI is typing": "AI در حال نوشتن است",
    "Hotkey": "میان‌بر",
}


def lang_normalize(code):
    return code if code in dict(LANGS) else "en"


def set_lang(code):
    global _LANG
    _LANG = lang_normalize(code)
    return _LANG


def get_lang():
    return _LANG


def tr(key, **kw):
    """متن کلید در زبان فعلی؛ کلید ناموجود/ترجمه‌ی خالی -> انگلیسی -> خود کلید. {name} با kw پر می‌شود."""
    row = STRINGS.get(key) or {}
    text = row.get(_LANG) or row.get("en") or key
    if kw:
        try:
            text = text.format(**kw)
        except (KeyError, IndexError, ValueError):
            pass
    return text


_RE_CORE = re.compile(r"^([^A-Za-z]*)(.*?)([^A-Za-z]*)$", re.S)
_RE_UI_WORDS = re.compile(r"[A-Za-z][A-Za-z &/'’,:()\-+.…]{1,59}")


def fa_text(text, seen=None):
    """متن انگلیسی برچسب -> فارسی (فقط در حالت fa). اول کل متن، بعد هسته‌ی حرفی با حفظ نشانه‌های ابتدا/انتها (▶ ＋ ... :).
    ترجمه‌نشده‌ها (شبیه برچسب رابط) توی مجموعه‌ی seen جمع می‌شوند تا بعدا کامل شوند."""
    t = str(text)
    if _LANG != "fa" or not t:
        return t
    hit = FA_UI.get(t) or FA_UI.get(t.strip())
    if hit:
        return hit if t == t.strip() else t[:len(t) - len(t.lstrip())] + hit + t[len(t.rstrip()):]
    m = _RE_CORE.match(t)
    core = m.group(2) if m else ""
    if m and core:
        hit = FA_UI.get(core)
        if hit:
            return m.group(1) + hit + m.group(3)
        for sep in (" (", ": "):                    # «برچسب (توضیح)» و «برچسب: مقدار»: هر قسمت جدا ترجمه می‌شود
            if sep in t:
                head, rest = t.split(sep, 1)
                body = rest.rstrip()
                close = ")" if sep == " (" and body.endswith(")") else ""
                inner = body[:-1] if close else rest
                fh, fr = fa_text(head, seen), fa_text(inner, seen)
                if fh != head or fr != inner:
                    return fh + sep + fr + close
        if seen is not None and _RE_UI_WORDS.fullmatch(core) and not any(ch.isdigit() for ch in core):
            seen.add(core)
    return t


# V4: پیام‌های وضعیت جمله‌ای (مثل «Testing 3/10 ... OK 2 · Dead 1») نه برچسب‌اند پس از همان نقطه‌ی نمایش (برچسب وضعیت، toast، flash) ترجمه می‌شوند؛
# هیچ ترجمه‌ی بعدازساخت و یهویی ندارند. اعداد، Mbps، ms و نام اکانت‌ها دست‌نخورده می‌مانند.
_MSG_FA = tuple((re.compile(p), r) for p, r in (
    (r"\bSpeed test\b", "تست سرعت"), (r"\bFull test\b", "تست کامل"), (r"\bDetect location\b", "تشخیص موقعیت"),
    (r"\bTesting\b", "در حال تست"), (r"\bSpeed(?= \d)", "سرعت"), (r"\bInfo(?= \d)", "اطلاعات"),
    (r"\bFastest\b", "سریع‌ترین"), (r"\bExported\b", "خروجی گرفته شد"), (r"\bRestricted\b", "محدود شد"),
    (r"\bImport\b", "ایمپورت"), (r"\bcancelled\b", "لغو شد"), (r"\bdone\b", "تمام شد"),
    (r"\baccounts\b", "اکانت"), (r"\bFailed\b", "ناموفق"), (r"\bDead\b", "خراب"), (r"\bOK\b", "سالم"),
    (r"\bcore\b", "هسته"), (r"\bCore\b", "هسته"), (r"\bfailed\b", "ناموفق"), (r"\btimeout\b", "تایم‌اوت"),
))
_RE_FA_LETTER = re.compile(r"[\u0600-\u06ff]")


def fa_msg(text):
    """پیام وضعیت/toast برای نمایش. فقط در fa عوض می‌کند؛ ایدمپوتنت (متن قبلا فارسی‌شده دوباره دست نمی‌خورد).
    کاراکتر RLM ابتدای پیام‌های ترکیبی جهت را یکسان می‌کند تا بین چپ‌به‌راست/راست‌به‌چپ پرش نکند."""
    t = str(text)
    if _LANG != "fa" or not t:
        return t
    t = fa_text(t)
    for rx, rep in _MSG_FA:
        t = rx.sub(rep, t)
    if _RE_FA_LETTER.search(t) and not t.startswith("\u200f"):
        t = "\u200f" + t
    return t


class MsgLabel(ttk.Label):
    """برچسب وضعیت که text را همان موقع نمایش از fa_msg می‌گذراند."""

    def configure(self, cnf=None, **kw):
        if isinstance(cnf, dict) and "text" in cnf:
            cnf = dict(cnf, text=fa_msg(cnf["text"]))
        if "text" in kw:
            kw["text"] = fa_msg(kw["text"])
        return super().configure(cnf, **kw)
    config = configure


def wizard_pages():
    """ترتیب صفحه‌های ویزارد (N12: اکانت <- برنامه‌ها <- وصل شو)."""
    return ("account", "progs", "connect")


def wizard_needed(settings, n_items, n_accounts):
    """ویزارد فقط برای نصب تازه: wizard_done نیست و نه برنامه‌ای هست نه اکانتی. کاربر قدیمی = بی‌صدا done."""
    if settings.get("wizard_done"):
        return False
    return n_items == 0 and n_accounts == 0
