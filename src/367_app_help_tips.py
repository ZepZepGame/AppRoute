    # ---------- فاز 15 (Y10): راهنمای کوتاه «؟» / «What is this column?» ----------
    # همه‌ی متن‌ها یک‌جا: کلید -> (en, fa). فقط خواندنی؛ هیچ اثری روی منطق ندارد. کلیدهای col:<id> = ستون‌های جدول اکانت‌ها (ACC_COLS).
    HELP_TIPS = {
        "col:star": ("The default account: apps set to «Default account» use it.", "اکانت پیش‌فرض؛ برنامه‌هایی که «اکانت پیش‌فرض» دارند از این می‌روند."),
        "col:name": ("Account name (you can rename it).", "اسم اکانت (می‌توانید عوضش کنید)."),
        "col:loc": ("Country flag of the server exit (from Info / Set location).", "پرچم کشوری که اکانت از آن بیرون می‌رود."),
        "col:protocol": ("Connection type: VLESS, VMess, Trojan, ... Opera and Hola accounts are unofficial and carry TCP only.",
                         "پروتکل اتصال اکانت. اکانت‌های اپرا و هولا غیررسمی‌اند و فقط ترافیک تی‌سی‌پی را می‌برند."),
        "col:speed": ("Download speed through this account in Mbps (Speed test).", "سرعت دانلود از این اکانت، به مگابیت بر ثانیه."),
        "col:delay": ("Real delay: time for a request to go out through the account and come back. Lower is better; 0/Timeout = no answer.",
                      "زمان رفت‌وبرگشت از داخل اکانت. کمتر بهتر است. تایم‌اوت یعنی جواب نمی‌دهد."),
        "col:ping": ("TCP ping to the server only (not through the account). A server can ping fine and still not work.",
                     "پینگ تا خود سرور. ممکن است خوب باشد ولی اکانت کار نکند. ستون تأخیر معتبرتر است."),
        "col:health": ("Account health: ✔ fine, ⚠ suspicious/unstable, ✖ leak or dead, ○ unknown. Click a cell for the reason.",
                       "سلامت اکانت: ✔ سالم، ⚠ مشکوک یا ناپایدار، ✖ نشت یا مرده، ○ نامشخص. روی سلول کلیک کن تا دلیلش را ببینی."),
        "col:apps": ("Programs that go through this account.", "برنامه‌هایی که از این اکانت می‌روند."),
        "col:address": ("Server address.", "آدرس سرور."),
        "col:port": ("Server port.", "پورت سرور."),
        "col:network": ("Transport: tcp, ws, grpc, ...", "روش انتقال داده."),
        "col:tls": ("Encryption layer: none, tls or reality.", "نوع رمزنگاری اتصال."),
        "col:chain": ("The chain(s) this account is a hop of, with its hop number.", "این اکانت حلقه‌ی کدام زنجیره است و حلقه‌ی چندم."),
        "col:speed_up": ("Upload speed in Mbps (Speed test).", "سرعت آپلود، به مگابیت بر ثانیه."),
        "col:country": ("Country and exit IP seen by websites (Info test).", "کشور و IP که سایت‌ها می‌بینند."),
        "col:isp": ("Internet provider of the exit IP.", "شرکت اینترنتیِ IP خروجی."),
        "col:dns": ("DNS server seen from this account (DNS leak check).", "DNS‌ای که از داخل این اکانت دیده می‌شود (بررسی نشت DNS)."),
        "col:status": ("Result of the last test.", "نتیجه‌ی آخرین تست."),
        # Programs / Traffic
        "col:tunnel": ("Route of the program: VPN (an account), Direct, or Best automatic. «Default account» follows the star account.",
                       "مسیر برنامه: VPN (یک اکانت)، مستقیم یا بهترین خودکار. «اکانت پیش‌فرض» از اکانت ستاره‌دار پیروی می‌کند."),
        "col:cooldown": ("Time left before the program may be started again.", "زمان باقی‌مانده تا بتوانی دوباره برنامه را اجرا کنی."),
        "guard": ("Guarded = this program may only use the VPN; if the VPN is down it has no internet instead of leaking.",
                  "محافظت‌شده = این برنامه فقط از VPN می‌رود؛ اگر VPN قطع باشد به‌جای نشت، اینترنت ندارد."),
        # Settings
        "set:core": ("Core settings: core download/version, ports, MTU, Allow LAN, Strict route, Kill-switch, auto restart, Stop when idle.",
                     "تنظیمات هسته‌ی تونل: دانلود، نسخه، پورت‌ها و رفتار هنگام قطعی."),
        "set:strict": ("Strict route: forces all traffic through the tunnel interface so nothing bypasses it (can break some local tools).",
                       "همه‌ی ترافیک را مجبور می‌کند از تونل رد شود. ممکن است بعضی ابزارهای محلی خراب شوند."),
        "set:lan": ("Allow LAN: other devices in your network may use the local proxy port.", "دستگاه‌های دیگر شبکه‌ی شما هم می‌توانند از پروکسی این کامپیوتر استفاده کنند."),
        "set:killswitch": ("Kill-switch: if the tunnel dies, blocked apps stay blocked instead of using your real IP.",
                           "اگر تونل قطع شود، برنامه‌های محافظت‌شده با IP واقعی وصل نمی‌شوند."),
        "set:stopidle": ("Stop when idle: close the core when no program needs the tunnel.", "وقتی هیچ برنامه‌ای تونل نمی‌خواهد، تونل خاموش می‌شود."),
        "set:routing": ("Routing & DNS: rules for which sites/apps go direct or through the VPN, and DNS servers.",
                        "مشخص می‌کند کدام سایت یا برنامه مستقیم برود و کدام از VPN. سرورهای DNS هم این‌جاست."),
        "set:lockdown": ("Lockdown: the firewall blocks internet for listed programs unless the tunnel is up. «Restore internet» always undoes it.",
                         "وقتی تونل خاموش است اینترنت برنامه‌های تونلی بسته می‌شود. «برگرداندن اینترنت» همیشه آن را باز می‌کند."),
        "set:tunnel_all": ("Tunnel entire system: every program on the PC goes through the VPN (except local/LAN).",
                           "همه‌ی برنامه‌های کامپیوتر از VPN می‌روند، به‌جز شبکه‌ی داخلی."),
        "set:sysproxy": ("System proxy: sets the Windows proxy so browsers/apps that respect it use the VPN.",
                         "پروکسی ویندوز را تنظیم می‌کند تا مرورگرها و برنامه‌های سازگار از VPN بروند."),
        "set:alsoproxy": ("Also use proxy: besides the tunnel rule, gives the program a private local proxy port.",
                          "علاوه بر تونل، یک پروکسی اختصاصی هم به برنامه می‌دهد."),
        "set:adelay": ("How often the delay of accounts in use is re-tested.", "هر چند وقت یک‌بار تأخیر اکانت‌های در حال استفاده دوباره تست شود."),
        # ستون‌های جدول Programs (pcol:<id>)
        "pcol:name": ("The program's name in this list.", "نام برنامه در این لیست."),
        "pcol:status": ("Idle = ready, Running = open now, Cooldown = waiting before it may start again.",
                        "آماده = آمادهٔ اجرا، در حال اجرا = الان باز است، کول‌داون = باید منتظر بمانی تا دوباره اجرا شود."),
        "pcol:elapsed": ("How long the program has been running.", "مدتی که برنامه از اجرایش گذشته."),
        "pcol:cooldown": ("Time left before the program may be started again.", "زمان باقی‌مانده تا بتوانی دوباره برنامه را اجرا کنی."),
        "pcol:tunnel": ("Route of the program: VPN (an account), Direct, or Best automatic. «Default account» follows the star account.",
                        "مسیر برنامه: VPN (یک اکانت)، مستقیم یا بهترین خودکار. «اکانت پیش‌فرض» از اکانت ستاره‌دار پیروی می‌کند."),
        "pcol:net": ("Network state: VPN = through an account, Free = direct internet, Guarded = VPN only (no internet if the VPN is down). While the tunnel is on, Windows may show SMTun as the interface even for a Free program; that is normal, the exit IP is what counts.",
                     "وضعیت شبکه: VPN = از اکانت، مستقیم = اینترنت معمولی، محافظت‌شده = فقط VPN (با قطع VPN اینترنت ندارد). وقتی تونل روشن است، ویندوز حتی برای برنامه‌ی آزاد هم رابط شبکه‌ی تونل را نشان می‌دهد؛ طبیعی است و ملاک، آی‌پی خروجی است."),
        "pcol:target": ("The file or shortcut that is started.", "فایل یا میانبری که اجرا می‌شود."),
        "pcol:start_in": ("Delay before the program starts after you press Start.", "فاصله بین زدن Start و اجرای واقعی برنامه."),
        "pcol:notes": ("Your own notes about this program.", "یادداشت‌های خودت دربارهٔ این برنامه."),
        # ستون‌های جدول تب Traffic (tcol:<id>)
        "tcol:name": ("The program, named after its exe file.", "برنامه، با نام فایل exe آن."),
        "tcol:status": ("Guarded = VPN only; Free = no special rule; Direct = explicitly direct; Blocked = its internet is closed.",
                        "محافظت‌شده = فقط VPN؛ آزاد = بدون قانون ویژه؛ مستقیم = صریحاً بدون تونل؛ بلاک‌شده = اینترنتش بسته است."),
        "tcol:route": ("Where its traffic goes: an account name, Direct, or reject (blocked).",
                       "ترافیکش از کجا می‌رود: نام یک اکانت، مستقیم، یا رد شده (بلاک)."),
        "tcol:speed": ("Current download / upload speed of the program.", "سرعت فعلی دانلود / آپلود برنامه."),
        "tcol:session": ("Internet data used since the app was opened.", "حجم اینترنتِ مصرفی از وقتی برنامه باز شده."),
        "tcol:today": ("Internet data used today.", "حجم اینترنتِ مصرفی امروز."),
        "tcol:month": ("Internet data used this month.", "حجم اینترنتِ مصرفی این ماه."),
        "tcol:total": ("Internet data used since counting started.", "حجم اینترنتِ مصرفی از شروع شمارش."),
        "tcol:lan": ("Local network (LAN) traffic; it is counted separately from the internet.",
                     "ترافیک شبکه‌ی محلی (LAN)؛ جدا از اینترنت شمرده می‌شود."),
        "tcol:last": ("The last time this program made a connection.", "آخرین باری که این برنامه اتصالی داشته."),
        "tcol:path": ("Full path of the program's exe file.", "مسیر کامل فایل exe برنامه."),
    }

    def help_text(self, key):
        row = self.HELP_TIPS.get(key)
        if not row:
            return ""
        return row[1] if get_lang() == "fa" else row[0]

    def help_attach(self, widget, key):
        """tooltip هم‌تم (بعد از ~0.5 ثانیه) با متن HELP_TIPS؛ زبان در لحظه‌ی نمایش خوانده می‌شود."""
        row = self.HELP_TIPS.get(key)
        if row is None or widget is None:
            return widget
        tip = Tip(widget, "", lambda: getattr(self, "_pal", None))
        orig = tip._enter

        def enter(e=None):
            tip.text = self.help_text(key)
            orig(e)
        tip._enter = enter
        try:                                                    # Tip بایند را با متد اصلی گرفته؛ دوباره به متد جدید ببند
            widget.bind("<Enter>", enter, add="+")
        except tk.TclError:
            pass
        return widget

    def help_column(self, cid):
        """پنجره‌ی کوچک «این ستون چیست؟»."""
        text = self.help_text(f"col:{cid}")
        if text:
            title = next((t for c, t, _w in self.ACC_COLS if c == cid), cid)
            messagebox.showinfo(self.settings_label("What is this column?"), f"{self.settings_label(title)}\n\n{text}", parent=self)

    def help_prg_column(self, cid):
        """«What is this column?» برای ستون جدول Programs."""
        text = self.help_text(f"pcol:{cid}")
        if text:
            messagebox.showinfo(self.settings_label("What is this column?"),
                                f"{self.settings_label(COL_TITLES.get(cid, cid))}\n\n{text}", parent=self)

    def help_tr_column(self, cid):
        """«What is this column?» برای ستون جدول Traffic (راست‌کلیک روی سربرگ)."""
        text = self.help_text(f"tcol:{cid}")
        if text:
            title = next((t for c, t, _w in self.TR_COLS if c == cid), cid)
            messagebox.showinfo(self.settings_label("What is this column?"), f"{self.settings_label(title)}\n\n{text}", parent=self)

    def help_menu_sync(self, menu, cid):
        """آیتم «What is this column?» را بالای منوی هدر Programs می‌گذارد (هر بار قبلی را پاک می‌کند)."""
        try:
            if getattr(self, "_help_menu_on", False):
                menu.delete(0, 1)
                self._help_menu_on = False
            if cid and f"pcol:{cid}" in self.HELP_TIPS:
                menu.insert_command(0, label="What is this column?", command=lambda c=cid: self.help_prg_column(c))
                menu.insert_separator(1)
                self._help_menu_on = True
        except tk.TclError:
            self._help_menu_on = False

    def help_missing(self):
        """ستون/تنظیمی که توضیح ندارد (برای ممیزی)."""
        miss = [f"col:{c}" for c, _t, _w in self.ACC_COLS if f"col:{c}" not in self.HELP_TIPS]
        miss += [f"pcol:{c}" for c in ALL_COLS if f"pcol:{c}" not in self.HELP_TIPS]
        miss += [f"tcol:{c}" for c, _t, _w in self.TR_COLS if f"tcol:{c}" not in self.HELP_TIPS]
        return miss
