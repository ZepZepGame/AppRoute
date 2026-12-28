# AppRoute

A Windows program and shortcut manager that sets the network route **per program**, powered by sing-box 1.14.11 and Xray 26.12.22.

مدیر برنامه و شورتکات برای ویندوز که برای **هر برنامه جداگانه** مسیر شبکه تعیین می‌کند. موتور آن sing-box 1.14.11 و Xray 26.12.22 است.

**Download / دانلود:** [Releases](https://github.com/ZepZepGame/AppRoute/releases/latest) → `AppRoute.exe`
Run as administrator / اجرا با دسترسی Administrator.

[English](#english) | [فارسی](#فارسی)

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
- **Two cores:** XHTTP, mKCP and VLESS encryption accounts run on Xray; choose Auto, sing-box or Xray per account.
- **Health:** delay and speed tests, failure reason shown, failover, exit IP check, diagnostics.
- **Lockdown:** blocks tunneled programs while the tunnel is down; **Restore internet** always lifts it.
- **UI:** simple Add / Edit window, rename in place, Mini mode docked to a screen edge with speed graph, Simple mode, tray icon, themes, English and Persian (translation in progress).
- **AI assistant (optional):** ask about selected text or an image under the mouse, fill forms, history, private mode, excluded apps. Content is sent to the AI service you configure, so do not select passwords or confidential data.
- **Safety:** password lock, daily backups, encrypted full export. Forgot the password? Run `AppRoute.exe --reset-lock`.

### Hotkeys

| Key | Action |
|---|---|
| `F2` | Edit program |
| `Alt+Up / Down` | Move row |
| `Ctrl+Shift+M` | Mini mode |
| `Ctrl+K` | Command palette |
| `Ctrl+Alt+Space` | Show or hide the window |
| `Ctrl+L` | Lock the app |
| `Ctrl+,` | Settings |
| `Alt+Left click` | AI question list |
| `Ctrl+Right click` | Explain text with AI |
| `Alt+Shift+F` | Fill a form with AI |

### Build from source

Requirements: Windows and Python 3.

1. `build.bat` joins the files in `src/` (order: `src/parts.txt`) into `shortcut_manager.pyw`.
2. `build_exe.bat` builds `dist\AppRoute.exe` with PyInstaller.

To bundle the cores, place these official downloads next to `build_exe.bat`: `sing-box-1.14.11-windows-amd64.zip` renamed to `core.zip`, and `Xray-windows-64.zip` (26.12.22) renamed to `xray.zip`. Psiphon core (optional) is not bundled: when a user adds a Psiphon account, the app offers to download the official pinned exe (sha256 checked) or to pick a file they downloaded. You need your own config file issued by Psiphon.

### Data and limitations

- App data stays on your computer and is not part of this repository.
- The exe is not code-signed, so Windows may show a warning.
- Some features have had little testing on real Windows systems. Please report problems in Issues.

---

## فارسی

### شروع سریع

1. دکمه‌ی **Add** را بزنید یا فایل برنامه را روی پنجره بکشید.
2. مشخص کنید برنامه از تونل برود یا آزاد بماند.
3. لینک اکانت خودتان را کپی کنید و دکمه‌ی **Connect** را بزنید. اکانت اضافه می‌شود و بهترین اکانت سالم وصل می‌شود.
4. اگر مشکلی پیش آمد، روی چراغ وضعیت کلیک کنید و **Fix it** را بزنید.

برنامه هیچ اکانت یا سروری همراه خود ندارد؛ اکانت را خودتان باید داشته باشید.

### امکانات

- **برنامه‌ها:** اجرا، آوردن به جلو و بستن؛ تایمر، استراحت اجباری و تأخیر در شروع؛ برچسب، فیلتر، جست‌وجو، جابه‌جایی ردیف‌ها و بازگردانی؛ چیدمان‌های آماده، شورتکات‌های ویژه و دستورها؛ نسخه‌ی جدای پروفایل برای بعضی برنامه‌ها؛ آمار استفاده با خروجی CSV.
- **مسیریابی:** برای هر برنامه یک اکانت مشخص، انتخاب خودکار بهترین، پروکسی دستی یا اینترنت مستقیم. پشتیبانی از VLESS، VMess، Trojan، Shadowsocks، Hysteria2، TUIC، WireGuard، SOCKS5، HTTP و اشتراک. حالت TUN؛ شبکه‌ی محلی همیشه مستقیم و DNS از داخل تونل.
- **دو هسته:** اکانت‌های XHTTP، mKCP و VLESS encryption با Xray اجرا می‌شوند؛ برای هر اکانت می‌توان خودکار، sing-box یا Xray را انتخاب کرد.
- **سلامت:** تست تأخیر و سرعت، نمایش دلیل خطا، جابه‌جایی خودکار، بررسی IP خروجی و عیب‌یابی.
- **Lockdown:** وقتی تونل قطع است، اینترنت برنامه‌های تونلی بسته می‌شود. با **Restore internet** همیشه باز می‌شود.
- **ظاهر:** پنجره‌ی ساده‌ی افزودن و ویرایش، تغییر نام با کلیک، نوار کوچک کنار لبه‌ی صفحه (Mini) با نمودار سرعت، حالت ساده، آیکون کنار ساعت، تم‌ها، فارسی و انگلیسی (ترجمه هنوز کامل نیست).
- **دستیار هوش مصنوعی (اختیاری):** پرسیدن درباره‌ی متن انتخاب‌شده یا تصویر زیر موس، پر کردن فرم، تاریخچه، حالت خصوصی و برنامه‌های مستثنا. محتوا برای سرویسی که تنظیم کرده‌اید فرستاده می‌شود؛ رمز و اطلاعات محرمانه را انتخاب نکنید.
- **امنیت:** قفل رمزدار، پشتیبان‌گیری روزانه و خروجی کامل رمزدار. برای رمز فراموش‌شده: `AppRoute.exe --reset-lock`

میان‌برها، روش ساخت و محدودیت‌ها در [بخش انگلیسی](#english) آمده است.

---

## Credits and license

AppRoute is MIT licensed (see `LICENSE`). It bundles [sing-box](https://github.com/SagerNet/sing-box/tree/v1.14.11) (GPL-3.0) and [Xray-core](https://github.com/XTLS/Xray-core) (MPL-2.0), both separate projects. The Psiphon core is not bundled; on request the app downloads [psiphon-tunnel-core](https://github.com/Psiphon-Labs/psiphon-tunnel-core/tree/f58f61c2c117bb1ae93b23c4330d6a9cb1c2b109) ([GPL-3.0](https://www.gnu.org/licenses/gpl-3.0.html)), a separate program by Psiphon Inc. Map data: Natural Earth / world-atlas. Flags: flag-icons (MIT).
