    # ---------- 2.4: متن Help > Usage و What's new (جای نسخه‌ی قدیمی 330 و 156d را می‌گیرد؛ هر دو زبان همین‌جا) ----------
    CHANGES_TEXT = """What's new

Version 2.4
• Chain connection: go through 2 to 4 accounts in a row (Tunnel > Chain), with a route map and a hop-by-hop test.
• Test through chain: right-click accounts to test them behind a healthy account.
• Send accounts, subscriptions, chains, groups and browser shortcuts to another computer (.arshare file, optional password).
• OpenVPN accounts inside the app, with no driver or extra program. Free VPN Gate servers (off by default).
• Psiphon accounts: the core is downloaded when needed; you need your own Psiphon config file.
• Ready rules and rule management in the Traffic tab; click a country flag on the map.
• Claude shortcuts: right-click to manage file access, extensions and MCP servers.
• A progress window when starting a tunneled program, with retry and cancel. Click the speed graph to see the delay.
• Choose what happens when the app closes: cut their internet (default), close the programs, or nothing.
• Changing the account of a running program keeps it blocked until the new account is ready.
• Fixed: full interface freeze, missing row colors, chain status always red, chain account list.

Version 2.3
• sing-box and Xray run at the same time. QR import, map animation, several AI attachments, Clash subscriptions, auto connect.
"""
    FA_UI["CHANGES_TEXT"] = """تغییرات جدید

نسخه‌ی ۲.۴
• اتصال زنجیره‌ای: عبور از ۲ تا ۴ اکانت پشت سر هم (تب تونل، بخش زنجیره)، با نقشه‌ی مسیر و تست مرحله‌ای.
• تست از طریق زنجیره: با راست‌کلیک، اکانت‌ها پشت یک اکانت سالم تست می‌شوند.
• ارسال اکانت، اشتراک، زنجیره، گروه و شورتکات مرورگر به رایانه‌ی دیگر (در یک فایل، با رمز اختیاری).
• اکانت اوپن‌وی‌پی‌ان داخل خود برنامه، بدون درایور و برنامه‌ی اضافه. سرورهای رایگان وی‌پی‌ان گیت (پیش‌فرض خاموش).
• اکانت سایفون: هسته در صورت نیاز دانلود می‌شود؛ فایل پیکربندی سایفون را خودتان باید داشته باشید.
• قانون‌های آماده و مدیریت قانون‌ها در تب ترافیک؛ کلیک روی پرچم کشور در نقشه.
• شورتکات‌های کلود: با راست‌کلیک، دسترسی فایل، افزونه‌ها و سرورهای آن مدیریت می‌شود.
• پنجره‌ی مرحله‌ها هنگام اجرای برنامه‌ی تونلی، با تست دوباره و لغو. با کلیک روی نمودار سرعت، تأخیر دیده می‌شود.
• انتخاب رفتار هنگام بسته شدن برنامه: قطع اینترنت آن‌ها (پیش‌فرض)، بستن برنامه‌ها، یا هیچ کار.
• با عوض کردن اکانت برنامه‌ی باز، تا آماده شدن اکانت تازه اینترنتش بسته می‌ماند.
• رفع شد: هنگ کامل پنجره، نبودن رنگ ردیف‌ها، قرمز ماندن وضعیت زنجیره، فهرست اکانت‌ها در زنجیره.

نسخه‌ی ۲.۳
• اجرای هم‌زمان دو هسته، وارد کردن از کیوآر، نقشه‌ی متحرک، چند پیوست در هوش مصنوعی، اشتراک کلش و اتصال خودکار.
"""

    # (انگلیسی، فارسی)؛ رشته‌ی تنها = کلید یا خط خالی
    HELP_BODY = (
        ("GETTING STARTED", "شروع کار"),
        ('• Press "Add" or drag a program onto the window, then choose tunnel or direct.',
         "• دکمه‌ی «افزودن» را بزنید یا فایل برنامه را روی پنجره بکشید، بعد تونل یا آزاد را انتخاب کنید."),
        ('• "Connect" adds a copied account link, picks a healthy account and turns the tunnel on.',
         "• دکمه‌ی «اتصال» لینک کپی‌شده را اضافه می‌کند، اکانت سالم را برمی‌گزیند و تونل را روشن می‌کند."),
        ('• If something goes wrong, click the status light and choose "Fix it".',
         "• اگر مشکلی پیش آمد، روی چراغ وضعیت بزنید و رفع آن را انتخاب کنید."),
        ("• The tunnel needs Windows administrator rights.", "• برای روشن شدن تونل، برنامه باید با دسترسی مدیر ویندوز اجرا شود."),
        "",
        ("PROGRAMS", "برنامه‌ها"),
        ("• Double-click a name to run it or bring it to front; right-click for everything else.",
         "• با دوبار کلیک روی نام، برنامه اجرا می‌شود یا جلو می‌آید؛ بقیه‌ی کارها در راست‌کلیک است."),
        ("• Timer, cooldown, tags, presets, special browser shortcuts, drag to reorder and undo.",
         "• زمان‌سنج، استراحت اجباری، برچسب، چیدمان آماده، شورتکات ویژه‌ی مرورگر، جابه‌جایی با موس و بازگردانی."),
        ("• Green: running. Red: wait. Yellow: less than two minutes left.",
         "• سبز یعنی در حال اجرا، قرمز یعنی باید صبر کنید، زرد یعنی کمتر از دو دقیقه مانده."),
        ("• On a Claude shortcut, right-click to manage its file access, extensions and MCP servers.",
         "• روی شورتکات کلود، با راست‌کلیک دسترسی فایل، افزونه‌ها و سرورهای آن را مدیریت کنید."),
        "",
        ("TUNNEL AND ACCOUNTS", "تونل و اکانت‌ها"),
        ("• Each program has its own route: an account, the automatic best one, or direct.",
         "• هر برنامه مسیر خودش را دارد: یک اکانت، بهترین اکانت به انتخاب خودکار، یا اینترنت مستقیم."),
        ("• Add links, subscriptions (also Clash), QR codes, OpenVPN files, VPN Gate or Psiphon.",
         "• لینک، اشتراک، کیوآر، فایل اوپن‌وی‌پی‌ان، وی‌پی‌ان گیت یا سایفون اضافه کنید."),
        ("• VPN Gate servers belong to strangers who can see the traffic.",
         "• سرورهای وی‌پی‌ان گیت متعلق به افراد ناشناس است و آن‌ها می‌توانند ترافیک را ببینند."),
        ("• Two cores work together; missing ones are installed from the core settings.",
         "• دو هسته کنار هم کار می‌کنند؛ هسته‌ی نصب‌نشده از تنظیمات هسته نصب می‌شود."),
        ("• Delay and speed tests, failover, exit IP check and diagnostics.",
         "• تست تأخیر و سرعت، جابه‌جایی هنگام قطعی، بررسی آی‌پی خروجی و عیب‌یابی."),
        ('• "Lockdown" blocks tunneled programs while the tunnel is down; "Restore internet" always opens it.',
         "• قفل اینترنت هنگام قطع تونل، برنامه‌های تونلی را می‌بندد؛ «بازگرداندن اینترنت» همیشه آن را باز می‌کند."),
        "",
        ("CHAIN", "زنجیره"),
        ("• In Tunnel > Chain choose 2 to 4 accounts. Traffic passes them in order; the last gives the exit IP.",
         "• در تب تونل، بخش زنجیره، ۲ تا ۴ اکانت برگزینید. ترافیک به ترتیب از آن‌ها رد می‌شود و آی‌پی خروجی مال آخری است."),
        ("• Type in a hop box to search. Save, then choose the chain as a program's route.",
         "• برای جستجو در کادر حلقه تایپ کنید. ذخیره کنید و زنجیره را مسیر برنامه قرار دهید."),
        ("• More hops are slower. OpenVPN cannot be a hop; Psiphon can only be first.",
         "• حلقه‌ی بیشتر یعنی سرعت کمتر. اوپن‌وی‌پی‌ان حلقه نمی‌شود و سایفون فقط حلقه‌ی اول است."),
        "",
        ("TRAFFIC, MAP AND SHARING", "ترافیک، نقشه و ارسال"),
        ("• The Traffic tab shows usage, limits and routing rules; the map shows where connections go.",
         "• تب ترافیک مصرف، سقف و قانون‌ها را دارد؛ نقشه مقصد اتصال‌ها را نشان می‌دهد."),
        ('• "Send to another system" (Tools menu) makes one file. Use a password: it contains your accounts.',
         "• «ارسال به سیستم دیگر» در فهرست ابزارها یک فایل می‌سازد. رمز بگذارید، چون اکانت‌های شما در آن است."),
        ('• The "No-account access" menu opens some blocked sites in a separate browser window.',
         "• فهرست «دسترسی بدون اکانت» بعضی سایت‌های بسته را در پنجره‌ی جدای مرورگر باز می‌کند."),
        "",
        ("MINI MODE AND SETTINGS", "نوار کوچک و تنظیمات"),
        ("• Mini mode (View menu) is a small bar; drag it to any screen edge.",
         "• نوار کوچک را از فهرست نما باز کنید و به هر لبه‌ی صفحه بکشید."),
        ("• Options > Settings: language, theme, app lock, hotkeys, backup, behaviour on exit.",
         "• در گزینه‌ها، بخش تنظیمات: زبان، تم، قفل برنامه، میان‌برها، پشتیبان و رفتار هنگام خروج."),
        ("• Simple mode shows only everyday things; nothing is erased.",
         "• حالت ساده فقط کارهای روزمره را نشان می‌دهد و چیزی پاک نمی‌شود."),
        "",
        ("AI ASSISTANT (optional)", "دستیار هوش مصنوعی (اختیاری)"),
        ("• Select text or point at a picture and use a shortcut; chat with attachments in the AI tab.",
         "• متنی را انتخاب کنید یا موس را روی تصویر ببرید و میان‌بر را بزنید؛ در تب هوش با پیوست گفتگو کنید."),
        ("• What you send leaves your computer. Do not send passwords or private data.",
         "• آنچه می‌فرستید از رایانه خارج می‌شود. رمز و اطلاعات محرمانه نفرستید."),
        "",
        ("HOTKEYS", "میان‌برها"),
        ("Open the question list:", "باز کردن فهرست پرسش‌ها:"), "Alt + Left click",
        ("Plain explanation of the text:", "توضیح ساده‌ی متن:"), "Ctrl + Right click",
        ("Fill a form with AI:", "پر کردن فرم با هوش مصنوعی:"), "Alt + Shift + F",
        ("Edit program:", "ویرایش برنامه:"), "F2",
        ("Move row:", "جابه‌جایی ردیف:"), "Alt + Up / Down",
        ("Mini mode:", "نوار کوچک:"), "Ctrl + Shift + M",
        ("Command list:", "فهرست فرمان‌ها:"), "Ctrl + K",
        ("Show or hide the window:", "نمایش یا پنهان کردن پنجره:"), "Ctrl + Alt + Space",
        ("App lock:", "قفل برنامه:"), "Ctrl + L",
        ("Settings window:", "پنجره‌ی تنظیمات:"), "Ctrl + ,",
        ("If you forget the lock password, run the program with:", "اگر رمز قفل را فراموش کردید، برنامه را با این گزینه اجرا کنید:"),
        "--reset-lock",
    )

    def show_help(self):
        fa = get_lang() == "fa"
        txt = "\n".join(x if isinstance(x, str) else x[1 if fa else 0] for x in self.HELP_BODY)
        if IS_WIN and not self.drop_ok:
            txt += fa_text('\n\nDragging files onto the window could not be enabled. Use the "Add" button.')
        dlg = tk.Toplevel(self)                    # متن بلند است: پنجره‌ی Text اسکرول‌دار
        dlg.title("Usage")
        dlg.transient(self)
        dlg.geometry("760x520")
        dlg.minsize(380, 260)
        frm = ttk.Frame(dlg, padding=8)
        frm.pack(fill="both", expand=True)
        tx = tk.Text(frm, wrap="word", height=10, width=40)
        sb = ttk.Scrollbar(frm, orient="vertical", command=tx.yview)
        tx.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y")
        tx.pack(side="left", fill="both", expand=True)
        tx.tag_configure("rtl", justify="right", spacing3=4)
        tx.tag_configure("ltr", justify="left", spacing3=4)
        for ln in txt.split("\n"):                 # خط فارسی راست‌چین با RLM، بقیه چپ‌چین (متن انگلیسی در حالت en)
            rtl = bool(_RE_FA_LETTER.search(ln))
            tx.insert("end", ("\u200f" if rtl else "\u200e") + ln + "\n", "rtl" if fa else "ltr")
        tx.bind("<Key>", lambda e: None if (e.state & 4) else "break")      # فقط Ctrl+C/A مجاز (R11)
        ttk.Button(dlg, text="Close", command=dlg.destroy).pack(pady=(0, 8))
        dlg.bind("<Escape>", lambda e: dlg.destroy())
