# ---------- W1/W2: ترجمه‌ی برچسب‌های جدید (آدرس پروکسی محلی + برنامه‌های متصل به اکانت) ----------
for _k, _v in {
    "Proxy:": "پروکسی:",
    "Copy address": "کپی آدرس",
    "Port...": "پورت...",
    "Programs on this account...": "برنامه‌های این اکانت...",
    "Use for proxy port": "استفاده برای پورت پروکسی",
    "Attached programs": "برنامه‌های متصل",
    "Manage...": "مدیریت...",
    "(none)": "(هیچ)",
    "Programs on account": "برنامه‌های اکانت",
    "Select all": "انتخاب همه",
    "Clear": "پاک کردن",
    "Apply": "اعمال",
    "Also use proxy": "پروکسی هم استفاده شود (علاوه بر تونل)",     # U28
    "Mark as closed / Start cooldown now": "بسته شد / شروع کول‌داون همین الان",     # Z1
    "Mark as closed": "بسته شد",                                                       # Z1
    "Default account": "اکانت پیش‌فرض",                                               # Y1
    "Direct (no VPN)": "مستقیم (بدون VPN)",                                             # Y1
    "\u2605 Best automatic": "\u2605 بهترین خودکار",                                     # Y1
    "Advanced route...": "مسیر پیشرفته...",                                              # Y1
    "No default account -> direct": "اکانت پیش‌فرض نیست ← مستقیم",            # Y1
    "VPN:": "VPN:",                                                                    # Y1
}.items():
    FA_UI.setdefault(_k, _v)                 # ترجمه‌ی موجود را عوض نمی‌کند

# ---------- W5/W6: ترجمه‌ی متن‌های حالت Mini (تب‌ها، کلیدها، منوی ⋯ و گزینه‌های Mini) ----------
MINI_TAB_FA = {"Prg": "برنامه", "Tun": "تونل", "Trf": "ترافیک", "AI": "AI"}      # برچسب کوتاه تب‌های Mini در حالت fa
MINI_FA_WORDS = (("Lockdown ON", "قفل شبکه روشن"), ("Cooldown", "کول‌داون"), ("Running", "در حال اجرا"),
                 ("Idle", "آماده"), ("Run", "اجرا"), ("CD", "کول‌داون"), ("Lock", "قفل"), ("ON", "روشن"))
for _k, _v in {
    "Core": "هسته", "Test": "تست", "Full test": "تست کامل", "Stop test": "توقف تست", "Stop": "توقف",
    "Lockdown ON": "قفل شبکه روشن", "Lockdown OFF": "قفل شبکه خاموش", "Lock": "قفل", "Net": "اینترنت",
    "System tunnel": "تونل سیستم", "System tunnel ON": "تونل سیستم روشن", "System tunnel OFF": "تونل سیستم خاموش",
    "All": "همه", "System proxy": "پروکسی سیستم", "Prx": "پرو", "Panel": "پنل", "Region": "ناحیه", "Shot": "عکس",
    "History": "تاریخچه", "Hist": "تاریخ", "Private ON": "خصوصی روشن", "Private OFF": "خصوصی خاموش", "Prv": "خصوصی",
    "Expand (full window)": "بازکردن پنجره‌ی کامل", "Exit program": "خروج از برنامه",
    "Dock: bottom": "چسبیدن: پایین", "Dock: top": "چسبیدن: بالا", "Dock: left": "چسبیدن: چپ", "Dock: right": "چسبیدن: راست",
    "1 row": "1 ردیف", "2 rows": "2 ردیف", "Full width": "عرض کامل",
    "Compact (near the clock, no reserve)": "فشرده (کنار ساعت، بدون رزرو)",
    "Reserve space (windows stop above the bar)": "رزرو جا (پنجره‌ها بالای نوار می‌ایستند)",
    "Auto-hide": "مخفی شدن خودکار", "Monitor": "مانیتور",
    "Esc / X returns to: full window": "Esc / X برمی‌گردد به: پنجره‌ی کامل", "Esc / X returns to: tray": "Esc / X برمی‌گردد به: سینی",
    "Use for selected program(s)": "استفاده برای برنامه‌ی انتخاب‌شده", "Test all (real delay)": "تست همه (تاخیر واقعی)",
    "Full test (all)": "تست کامل (همه)", "TCP ping": "پینگ TCP", "Test delay": "تست تاخیر", "Speed test": "تست سرعت",
    "Info (IP / location)": "اطلاعات (IP / مکان)", "Set as default": "تنظیم به‌عنوان پیش‌فرض", "Set location...": "تنظیم مکان...",
    "Restrict to VPN": "محدود به VPN", "Release (free)": "آزاد کردن", "Set Direct (explicit)...": "مستقیم صریح...",
    "Block internet": "مسدود کردن اینترنت", "Open location": "باز کردن محل فایل",
    "untested": "تست‌نشده", "timeout": "بدون پاسخ", "Minimize button opens Mini": "دکمه‌ی Minimize حالت Mini را باز کند",
}.items():
    FA_UI.setdefault(_k, _v)

# ---------- Y2: ترجمه‌ی یکپارچه‌ی «مقدار‌های حالت/شبکه» جدول Programs و عنوان پنجره ----------
# مقدارهای ثابت (نه نام داده‌ی کاربر) فقط در نقطه‌ی نمایش فارسی می‌شوند؛ وضعیت داخلی (self.states، تگ ردیف، کلید مرتب‌سازی)
# همیشه انگلیسی می‌ماند، پس هیچ کدی به متن سلول وابسته نیست (R5).
STATE_FA = {
    "Running": "در حال اجرا", "Cooldown": "کول‌داون", "Idle": "آماده", "Ends < 2 min": "کمتر از ۲ دقیقه",
    "Tunnel": "VPN", "Free": "مستقیم", "Direct": "مستقیم",
    "Starting": "در حال شروع", "Stopped": "متوقف", "Dead": "مرده", "Guarded": "محافظت‌شده",
    "Blocked": "مسدود", "Failed": "ناموفق", "Timeout": "تایم‌اوت", "Admin": "ادمین",
    "Manual proxy": "پروکسی دستی", "Auto": "خودکار",
    "(group missing)": "(گروه پیدا نشد)", "(account missing)": "(اکانت پیدا نشد)",
}
_STATE_GLYPHS = "\u25cf\u25cb\u25d4\u25c9\u2605\u21c4 "


def state_fa(text):
    """Y2: مقدار ثابت حالت/شبکه برای نمایش (فقط در fa). نشانه‌ی ابتدایی (● ○ ◔ ◉ ★ ⇄) و بقیه‌ی متن (نام اکانت) حفظ می‌شود؛
    «Auto: name» فقط بخش Auto را ترجمه می‌کند. متن ناشناخته دست‌نخورده می‌ماند؛ ایدمپوتنت."""
    t = str(text)
    if not t or get_lang() != "fa":
        return t
    body = t.lstrip(_STATE_GLYPHS)
    head = t[:len(t) - len(body)]
    hit = STATE_FA.get(body)
    if hit is None and body.startswith("Auto: "):
        hit = STATE_FA["Auto"] + ": " + body[6:]
    return head + hit if hit is not None else t


# فاز 16 (N5/N7)
for _k, _v in {
    "Open data folder": "باز کردن پوشه‌ی داده‌ها", "Ask when closing": "موقع بستن بپرس",
    "Close AppRoute": "بستن AppRoute", "Minimize to tray": "کنار ساعت", "Don't ask again": "دیگر نپرس",
}.items():
    FA_UI.setdefault(_k, _v)
