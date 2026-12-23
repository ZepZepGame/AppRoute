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
    # ریستور از shortcuts.json
    "Import zip / json...": "وارد کردن zip / json...",
}.items():
    FA_UI.setdefault(_k, _v)
