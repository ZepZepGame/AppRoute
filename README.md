# AppRoute

مدیر برنامه و شورتکات برای ویندوز که برای **هر برنامه جداگانه** مسیر شبکه تعیین می‌کند. موتور آن sing-box 1.14.4 است.

A Windows program and shortcut manager that sets the network route **per program**, powered by sing-box 1.14.4.

**دانلود / Download:** [Releases](https://github.com/alizabihi11318-arch/AppRoute/releases/latest) → `AppRoute.exe`
اجرا با دسترسی Administrator / Run as administrator.

[فارسی](#فارسی) | [English](#english)

---

## فارسی

### شروع سریع

1. دکمه‌ی **Add** را بزنید یا فایل برنامه را روی پنجره بکشید.
2. مشخص کنید برنامه از تونل برود یا آزاد بماند.
3. لینک اکانت خودتان را کپی کنید و دکمه‌ی **Connect** را بزنید. اکانت اضافه می‌شود و بهترین اکانت سالم وصل می‌شود.
4. اگر مشکلی پیش آمد، روی چراغ وضعیت کلیک کنید و **Fix it** را بزنید.

برنامه هیچ اکانت یا سروری همراه خود ندارد؛ اکانت را خودتان باید داشته باشید.

### مدیریت برنامه‌ها

- اجرا یا آوردن پنجره به جلو با دوبار کلیک؛ بستن یک برنامه یا همه‌ی آن‌ها.
- تایمر، استراحت اجباری (Cooldown) و تأخیر در شروع. سبز یعنی در حال اجرا، قرمز یعنی باید صبر کنید، زرد یعنی کمتر از دو دقیقه مانده.
- برچسب، فیلتر، جست‌وجو، مرتب‌سازی با کشیدن ردیف‌ها و بازگردانی (Undo).
- چیدمان‌های آماده (Presets)، شورتکات‌های ویژه و دستورها.
- ساخت نسخه‌ی جدا از پروفایل برای بعضی برنامه‌ها.
- آمار استفاده و خروجی CSV.

### تونل و مسیریابی

- برای هر برنامه: یک اکانت مشخص، انتخاب خودکار بهترین اکانت، پروکسی دستی، یا اینترنت مستقیم.
- لینک‌های VLESS، VMess، Trojan، Shadowsocks، Hysteria2، TUIC، WireGuard، SOCKS5 و HTTP، و اشتراک (Subscription).
- حالت TUN؛ شبکه‌ی محلی همیشه مستقیم است. DNS از داخل تونل رد می‌شود.
- تست تأخیر و سرعت، مرتب‌سازی، حذف اکانت‌های خراب و جابه‌جایی خودکار (Failover).
- **Lockdown:** وقتی تونل قطع است، اینترنت برنامه‌های تونلی بسته می‌شود. با **Restore internet** همیشه باز می‌شود.
- بررسی IP خروجی هر برنامه و عیب‌یابی تونل.

### ظاهر

- **Mini mode:** نوار کوچک کنار هر لبه‌ی صفحه (`Ctrl+Shift+M`).
- **Simple mode** برای دیدن فقط کارهای روزمره.
- آیکون کنار ساعت، تم‌ها، زبان فارسی و انگلیسی (ترجمه هنوز کامل نیست).

### دستیار هوش مصنوعی (اختیاری)

- متن را انتخاب کنید و سؤال آماده را با میان‌بر بپرسید: `Alt+Left click` فهرست سؤال‌ها، `Ctrl+Right click` توضیح متن.
- پرسیدن درباره‌ی تصویر زیر موس و پر کردن فرم (`Alt+Shift+F`).
- تاریخچه، حالت خصوصی و فهرست برنامه‌های مستثنا.
- **توجه:** متن یا تصویر برای سرویس هوش مصنوعی‌ای که تنظیم کرده‌اید فرستاده می‌شود. رمز و اطلاعات محرمانه را انتخاب نکنید.

### امنیت و پشتیبان‌گیری

- قفل برنامه با رمز (`Ctrl+L`). اگر رمز را فراموش کردید: `AppRoute.exe --reset-lock`
- پشتیبان‌گیری روزانه و خروجی کامل رمزدار.

### میان‌برها

| کلید | کار |
|---|---|
| `F2` | ویرایش برنامه |
| `Alt+Up / Down` | جابه‌جایی ردیف |
| `Ctrl+Shift+M` | حالت Mini |
| `Ctrl+K` | فهرست دستورها |
| `Ctrl+Alt+Space` | نمایش یا پنهان کردن پنجره |
| `Ctrl+L` | قفل برنامه |
| `Ctrl+,` | تنظیمات |

---

## English

### Quick start

1. Press **Add** or drag a program onto the window.
2. Choose whether it goes through the tunnel or stays direct.
3. Copy your account link and press **Connect**. The account is added and the best healthy one is used.
4. If something fails, click the status light and choose **Fix it**.

No accounts or servers are included; bring your own.

### Features

- **Programs:** run, focus, close; timers, cooldowns and start delay; tags, filters, search, drag to reorder, undo; presets, special shortcuts and commands; separate profile copies for some apps; usage statistics with CSV export.
- **Routing:** per program choose a specific account, automatic best, manual proxy or direct. VLESS, VMess, Trojan, Shadowsocks, Hysteria2, TUIC, WireGuard, SOCKS5, HTTP and subscriptions. TUN mode, LAN always direct, DNS through the tunnel.
- **Health:** delay and speed tests, failover, exit IP check, diagnostics.
- **Lockdown:** blocks tunneled programs while the tunnel is down; **Restore internet** always lifts it.
- **UI:** Mini mode docked to a screen edge, Simple mode, tray icon, themes, Persian and English (translation in progress).
- **AI assistant (optional):** ask about selected text or an image under the mouse, fill forms, history, private mode, excluded apps. Content is sent to the AI service you configure.
- **Safety:** password lock, daily backups, encrypted full export.

## Build from source

Requirements: Windows and Python 3.

1. `build.bat` joins the files in `src/` (order: `src/parts.txt`) into `shortcut_manager.pyw`.
2. `build_exe.bat` builds `dist\AppRoute.exe` with PyInstaller.

To bundle the core, download the official `sing-box-1.14.4-windows-amd64.zip`, rename it to `core.zip` and place it next to `build_exe.bat`.

## Data and limitations

- App data stays on your computer and is not part of this repository.
- The exe is not code-signed, so Windows may show a warning.
- Some features have had little testing on real Windows systems. Please report problems in Issues.

## Credits and license

AppRoute is MIT licensed (see `LICENSE`). It bundles [sing-box](https://github.com/SagerNet/sing-box/tree/v1.14.4) (GPL-3.0), a separate project. Map data: Natural Earth / world-atlas. Flags: flag-icons (MIT).
