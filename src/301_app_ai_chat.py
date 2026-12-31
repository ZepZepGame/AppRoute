    # ---------- NA1/NA2/NA4/NA5: چت مستقیم در تب AI ----------
    for _en, _fa in (("API key", "کلید دسترسی"), ("Address", "نشانی سرویس"), ("Model", "مدل"),
                     ("Connect via", "مسیر اتصال"), ("List models", "فهرست مدل‌ها"), ("New chat", "گفتگوی تازه"),
                     ("Send", "ارسال"), ("Attach...", "پیوست..."), ("Remove attachment", "حذف پیوست"),
                     ("Copy answer", "کپی جواب"), ("Free Google key...", "کلید رایگان گوگل..."),
                     ("Default (limited use)", "پیش‌فرض (استفاده‌ی محدود)"), ("Open the key page", "باز کردن صفحه‌ی کلید"),
                     ("Use Google address and model", "گذاشتن نشانی و مدل گوگل"), ("Google API key", "کلید گوگل")):
        FA_UI.setdefault(_en, _fa)
    FA_UI.setdefault("You", "شما")
    FA_UI.setdefault("Assistant", "هوش مصنوعی")
    FA_UI.setdefault("Image attached", "تصویر پیوست شد")
    FA_UI.setdefault("File attached: {0}", "فایل پیوست شد: {0}")
    FA_UI.setdefault("Images attached: {0}", "تعداد تصویر پیوست‌شده: {0}")
    FA_UI.setdefault("Too many attachments.", "تعداد پیوست‌ها زیاد است.")
    FA_UI.setdefault("The attached files hold too much text.", "متن فایل‌های پیوست خیلی زیاد است.")
    FA_UI.setdefault("PDF reading is not included in this build.", "خواندن پی‌دی‌اف در این نسخه گذاشته نشده است.")
    FA_UI.setdefault("This file is too large or cannot be read as text or image.",
                     "این فایل خیلی بزرگ است یا متنش خوانده نمی‌شود.")
    FA_UI.setdefault("This file is too large or is not text or an image.", "این فایل خیلی بزرگ است یا متن یا تصویر نیست.")
    FA_UI.setdefault("Could not get the model list.", "فهرست مدل‌ها دریافت نشد.")
    FA_UI.setdefault("1. Open the key page and sign in with your Google account.\n2. Press Create API key and copy the key.\n3. Paste it into the API key box, then press the button below.\nThe site may not open or may be unavailable from Iran without a tunnel; in that case choose a tunnel account in Connect via.",
                     "۱. صفحه‌ی کلید را باز کنید و با حساب گوگل وارد شوید.\n۲. دکمه‌ی ساخت کلید را بزنید و کلید را کپی کنید.\n۳. آن را در کادر کلید دسترسی بچسبانید و دکمه‌ی پایین را بزنید.\nاین سایت ممکن است از ایران بدون تونل باز نشود؛ در آن صورت در مسیر اتصال یک حساب تونل انتخاب کنید.")

    def ai_chat_build(self, box):
        cfg = self.ai.get("tab_chat") if isinstance(self.ai.get("tab_chat"), dict) else {}
        key = unprotect_secret(cfg.get("api_key", "")) if cfg.get("api_key") else ""
        self.tc_vars = {"key": tk.StringVar(value=key), "base": tk.StringVar(value=cfg.get("base_url", "")),
                        "model": tk.StringVar(value=cfg.get("model", "")), "via": tk.StringVar()}
        choices = self.ai_via_choices()
        self.tc_vars["via"].set(next((t for t, x in choices.items() if x == cfg.get("via")), "Direct"))
        self.tc_turns, self.tc_attach, self.tc_file = [], None, None
        self.tc_cancel, self.tc_busy, self.tc_conv, self.tc_answer = None, False, uuid.uuid4().hex, ""

        conn = ttk.Frame(box)
        conn.grid(row=2, column=0, sticky="ew", pady=(10, 4))
        conn.columnconfigure(1, weight=1)
        conn.columnconfigure(3, weight=1)
        ttk.Label(conn, text="API key").grid(row=0, column=0, sticky="w", padx=(0, 6), pady=2)
        ent_key = ttk.Entry(conn, textvariable=self.tc_vars["key"], show="\u2022")
        ent_key.grid(row=0, column=1, sticky="ew", pady=2)
        ttk.Label(conn, text="Address").grid(row=0, column=2, sticky="w", padx=6, pady=2)
        ent_base = ttk.Entry(conn, textvariable=self.tc_vars["base"])
        ent_base.grid(row=0, column=3, columnspan=2, sticky="ew", pady=2)
        ttk.Label(conn, text="Model").grid(row=1, column=0, sticky="w", padx=(0, 6), pady=2)
        self.tc_model_box = ttk.Combobox(conn, textvariable=self.tc_vars["model"])
        self.tc_model_box.grid(row=1, column=1, sticky="ew", pady=2)
        ttk.Label(conn, text="Connect via").grid(row=1, column=2, sticky="w", padx=6, pady=2)
        via = ttk.Combobox(conn, textvariable=self.tc_vars["via"], state="readonly",
                           postcommand=lambda: via.configure(values=list(self.ai_via_choices())))
        via.grid(row=1, column=3, sticky="ew", pady=2)
        ttk.Button(conn, text="List models", command=self.ai_chat_models).grid(row=1, column=4, padx=(6, 0))
        for ent, var in ((ent_key, "key"), (ent_base, "base"), (self.tc_model_box, "model")):
            self.ai_chat_placeholder(ent, self.tc_vars[var])
        ttk.Button(conn, text="Free Google key...", command=self.ai_chat_google).grid(
            row=2, column=0, columnspan=2, sticky="w", pady=(4, 0))

        wrap = ttk.Frame(box)
        wrap.grid(row=3, column=0, sticky="nsew")
        box.rowconfigure(3, weight=1)
        self.tc_log = tk.Text(wrap, height=5, wrap="word", state="disabled")
        bar = ttk.Scrollbar(wrap, orient="vertical", command=self.tc_log.yview)
        self.tc_log.configure(yscrollcommand=bar.set)
        bar.pack(side="right", fill="y")
        self.tc_log.pack(side="left", fill="both", expand=True)
        self.tc_blocks, self.tc_error, self.tc_job = [], "", None      # گفتگوی مشترک تب AI و Mini
        self.tc_log.configure(font=(ui_font_family(self), 10))
        self.tc_log.tag_configure("rtl", justify="right")
        self.tc_log.tag_configure("code", font=("Consolas", 10))
        rtl_bind(self.tc_log, self.ai_chat_render)
        self.tc_view = rtl_view(self.tc_log)      # ویندوز: نمایش متن فارسی در کادر خود ویندوز

        self.tc_note = ttk.Label(box, justify="left")
        self.tc_note.grid(row=4, column=0, sticky="w", pady=(4, 0))
        self.tc_input = tk.Text(box, height=3, wrap="word", undo=True)
        self.tc_input.grid(row=5, column=0, sticky="ew", pady=4)
        self.tc_input.bind("<Return>", self.ai_chat_enter)
        self.tc_input.bind("<Control-KeyPress>", self.ai_chat_paste)
        rtl_entry_bind(self.tc_input)

        btns = ttk.Frame(box)
        btns.grid(row=6, column=0, sticky="w")
        for text, cmd in (("Send", self.ai_chat_send), ("Stop", self.ai_chat_stop), ("New chat", self.ai_chat_new),
                          ("Attach...", self.ai_chat_attach), ("Remove attachment", self.ai_chat_detach),
                          ("Copy answer", self.ai_chat_copy)):
            ttk.Button(btns, text=text, command=cmd).pack(side="left", padx=(0, 6))

    def ai_chat_placeholder(self, entry, var):
        pal = getattr(self, "_pal", None) or {}
        hint = tk.Label(entry, text=fa_text("Default (limited use)"), bd=0, cursor="xterm",
                        bg=pal.get("field", "#ffffff"), fg=pal.get("dim", "#666666"))
        hint.bind("<Button-1>", lambda e: entry.focus_set())

        def sync(*_):
            if var.get() or self.focus_get() == entry:
                hint.place_forget()
            else:
                hint.place(x=8, rely=0.5, anchor="w")
        var.trace_add("write", sync)
        entry.bind("<FocusIn>", lambda e: hint.place_forget(), add="+")
        entry.bind("<FocusOut>", lambda e: None if var.get() else hint.place(x=8, rely=0.5, anchor="w"), add="+")
        if not var.get():
            hint.place(x=8, rely=0.5, anchor="w")

    def ai_chat_profile(self):
        """کادرهای خالی = سرور پیش‌فرض. کلید داخلی هرگز به نشانی کاربر فرستاده نمی‌شود."""
        key, base, model = (self.tc_vars[k].get().strip() for k in ("key", "base", "model"))
        if not key and not base:
            found = next((p for p in self.ai.get("profiles", []) if ai_is_builtin(p)), None)
            p = dict(found or {"id": "router", "name": "Default router", "kind": "openai", "base_url": "",
                               "api_key": "", "model": "", "via": "direct", "builtin": True})
            if model:
                p["model"] = model
            return p
        return {"id": "tab", "name": "tab", "kind": "anthropic" if "api.anthropic.com" in base else "openai",
                "base_url": base, "api_key": protect_secret(key) if key else "", "model": model,
                "via": self.ai_via_choices().get(self.tc_vars["via"].get(), "direct")}

    def ai_chat_save(self):
        key = self.tc_vars["key"].get().strip()
        self.ai["tab_chat"] = {"api_key": protect_secret(key) if key else "",
                               "base_url": self.tc_vars["base"].get().strip(),
                               "model": self.tc_vars["model"].get().strip(),
                               "via": self.ai_via_choices().get(self.tc_vars["via"].get(), "direct")}
        self.ai_write()

    def ai_chat_add(self, text, head=None):
        if head or not self.tc_blocks:
            self.tc_blocks.append([head, text])
        else:
            self.tc_blocks[-1][1] += text
        if self.tc_job is None:
            self.tc_job = self.after(60, self.ai_chat_render)      # جریان جواب: حداکثر ~16 بار در ثانیه

    def ai_chat_render(self):
        if self.tc_job is not None:
            self.after_cancel(self.tc_job)
            self.tc_job = None
        log = self.tc_log
        view = self.tc_view
        if view is not None:
            try:
                blocks = [(fa_text(h) + ":" if h else h, b) for h, b in self.tc_blocks]
                text = rtln_view_text(blocks)
                if not has_rtl(text):
                    view.hide()
                elif view.selecting():                  # تا انتخاب هست متن عوض نشود
                    self.tc_job = self.after(500, self.ai_chat_render)
                    return
                else:
                    log.configure(state="normal")
                    log.delete("1.0", "end")
                    log.configure(state="disabled")
                    view.show(text, self.tc_busy)
                    return
            except (OSError, AttributeError, tk.TclError) as e:
                self.log(f"rtl view: {type(e).__name__}")
                view.hide()
                self.tc_view = None
        top, bottom = log.yview()
        log.configure(state="normal")
        log.delete("1.0", "end")
        for i, (head, body) in enumerate(self.tc_blocks):
            if i:
                log.insert("end", "\n")
            if head:
                rtl_insert(log, fa_text(head) + ":")
            if body:
                rtl_insert(log, body)
        log.configure(state="disabled")
        if bottom > 0.98:
            log.see("end")
        else:
            log.yview_moveto(top)

    def ai_chat_enter(self, e):
        if e.state & 0x1:           # Shift+Enter = خط تازه
            return None
        self.ai_chat_send()
        return "break"

    def ai_chat_send(self):
        text = self.tc_input.get("1.0", "end-1c").strip()
        if self.tc_busy or not (text or self.tc_attach or self.tc_file):
            return
        turn = {"role": "user", "text": text, "shown": text}
        if self.tc_file:
            turn["text"] = text + "".join(f"\n\n--- {name} ---\n{body}" for name, body in self.tc_file)
            turn["shown"] = text + "\n[" + ", ".join(name for name, _b in self.tc_file) + "]"
        if self.tc_attach:
            turn["image"] = self.tc_attach
        if self.ai_chat_submit(turn):
            self.tc_input.delete("1.0", "end")
            self.ai_chat_detach()

    def ai_chat_submit(self, turn):
        """یک پیام را در گفتگوی مشترک (تب AI و Mini) می‌فرستد. -> False اگر فرستاده نشد."""
        if self.tc_busy:
            return False
        try:
            profile = self.ai_chat_profile()
            self.ai_chat_save()
        except Exception as e:
            self.log(f"ai chat profile: {type(e).__name__}")
            self.tc_note.configure(text=fa_text('Not saved: {0}').format(type(e).__name__))
            return False
        image = bool(turn.get("image"))
        self.tc_turns.append(turn)
        self.ai_chat_add(turn["shown"] + (" [\U0001F5BC]" if image else ""), "You")
        self.ai_chat_add("", "Assistant")
        self.tc_busy, self.tc_answer, self.tc_error, self.tc_cancel = True, "", "", threading.Event()
        conv, cancel = self.tc_conv, self.tc_cancel
        self.mini_chat_sync(True)

        def delta(piece):
            if conv == self.tc_conv and cancel is self.tc_cancel:
                self.tc_answer += piece
                self.ai_chat_add(piece)
                self.mini_chat_sync()

        def done(ok, res):
            if conv != self.tc_conv or cancel is not self.tc_cancel:
                return
            self.tc_busy = False
            answer = str(res) if ok else self.tc_answer
            if ok and not self.tc_answer:
                self.ai_chat_add(answer)
            elif not ok:
                self.tc_error = str(res)
                self.ai_chat_add(("\n" if answer else "") + f"\u26a0 {res}")
            if answer:
                self.tc_turns.append({"role": "assistant", "text": answer})
                import types
                self.ai_record(types.SimpleNamespace(turns=self.tc_turns, meta={}, source="", image=image,
                                                     conv_id=conv))
            else:
                self.tc_turns.pop()
            self.mini_chat_sync()

        send = [{k: t[k] for k in ("role", "text", "image") if k in t} for t in self.tc_turns[-20:]]
        try:
            self.ai_send(send, delta, done, cancel, profile)
        except Exception as e:
            self.log(f"ai chat send: {type(e).__name__}")
            done(False, type(e).__name__)
        return True

    def ai_chat_stop(self):
        if self.tc_busy and self.tc_cancel:
            self.tc_cancel.set()

    def ai_chat_new(self):
        self.ai_chat_stop()
        self.tc_turns, self.tc_conv, self.tc_answer, self.tc_busy = [], uuid.uuid4().hex, "", False
        self.tc_blocks, self.tc_error = [], ""
        self.ai_chat_render()
        self.ai_chat_detach()
        self.mini_chat_sync(True)

    def ai_chat_copy(self):
        ans = next((t["text"] for t in reversed(self.tc_turns) if t["role"] == "assistant"), "")
        if ans:
            self.clipboard_clear()
            self.clipboard_append(ans)

    def ai_chat_detach(self):
        self.tc_attach = self.tc_file = None
        self.tc_note.configure(text="")

    def ai_chat_note(self):
        """NA3: خلاصه‌ی پیوست‌ها زیر کادر گفتگو."""
        parts = [fa_text("File attached: {0}").format(", ".join(n for n, _b in self.tc_file))] if self.tc_file else []
        if self.tc_attach:
            parts.append(fa_text("Images attached: {0}").format(len(self.tc_attach)))
        self.tc_note.configure(text=" | ".join(parts))

    def ai_chat_attach(self):
        problem = ""
        for path in filedialog.askopenfilenames(parent=self):
            try:
                problem = self.ai_chat_attach_one(path) or problem
            except ImportError:
                problem = "PDF reading is not included in this build."
            except (OSError, ValueError):
                problem = "This file is too large or cannot be read as text or image."
        self.ai_chat_note()
        if problem:
            self.tc_note.configure(text=fa_text(problem))

    def ai_chat_attach_one(self, path):
        """یک فایل به پیوست‌ها اضافه می‌شود. -> متن مشکل یا \"\"."""
        ext = os.path.splitext(path)[1].lower()
        mime = {".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".webp": "image/webp",
                ".gif": "image/gif"}.get(ext)
        have = (self.tc_attach if mime else self.tc_file) or []
        if len(have) >= AI_ATTACH_MAX:
            return "Too many attachments."
        if mime or ext not in AI_DOC_EXT:
            if os.path.getsize(path) > (5 if mime else 0.2) * 1024 * 1024:
                raise ValueError("size")
            with open(path, "rb") as f:
                data = f.read()
        if mime:
            self.tc_attach = have + [f"data:{mime};base64," + base64.b64encode(data).decode("ascii")]
            return ""
        if ext in AI_DOC_EXT:
            body = ai_doc_text(path)
        else:
            if b"\0" in data:
                raise ValueError("binary")
            body = data.decode("utf-8", "replace")[:AI_DOC_MAX_CHARS]
        if sum(len(b) for _n, b in have) + len(body) > 2 * AI_DOC_MAX_CHARS:
            return "The attached files hold too much text."
        self.tc_file = have + [(os.path.basename(path), body)]
        return ""

    def ai_chat_paste(self, e):
        """Ctrl+V: اگر کلیپ‌بورد تصویر داشت پیوست شود؛ وگرنه رفتار عادی ادیت."""
        if not (IS_WIN and e.keycode == 86 and not e.state & 0x20000):
            return None
        try:
            img = clipboard_image()
            if img is None:
                return None
            if len(self.tc_attach or []) >= AI_ATTACH_MAX:
                self.tc_note.configure(text=fa_text("Too many attachments."))
                return "break"
            self.tc_attach = (self.tc_attach or []) + [image_data_url(*img)]
        except Exception as err:
            self.log(f"clipboard image: {type(err).__name__}")
            return None
        self.ai_chat_note()
        return "break"

    def ai_chat_models(self):
        try:
            p = self.ai_chat_profile()
        except Exception as e:
            self.log(f"ai chat profile: {type(e).__name__}")
            return
        key = ai_key_of(p)

        def work():
            if p["via"] == "direct" or ai_is_local(ai_base_url(p)):
                return ai_list_models(p, key)
            with self._sel_lock:
                return ai_list_models(p, key, self.sub_proxy_url({"via": p["via"]}))

        def done(ok, res):
            if ok:
                self.tc_model_box["values"] = list(res)
                self.tc_model_box.event_generate("<Down>")
            else:
                self.log(f"ai models failed: {type(res).__name__}")
                self.tc_note.configure(text=fa_text("Could not get the model list."))
        self.run_bg(work, done)

    def ai_chat_google(self):
        import webbrowser
        win = tk.Toplevel(self)
        win.title(fa_text("Google API key"))
        win.transient(self)
        ttk.Label(win, justify="left", wraplength=460, padding=12,
                  text=fa_text("1. Open the key page and sign in with your Google account.\n2. Press Create API key and copy the key.\n3. Paste it into the API key box, then press the button below.\nThe site may not open or may be unavailable from Iran without a tunnel; in that case choose a tunnel account in Connect via.")).pack(fill="x")

        def use():
            self.tc_vars["base"].set("https://generativelanguage.googleapis.com/v1beta/openai")
            self.tc_vars["model"].set("gemini-3.8-flash")
            win.destroy()
        row = ttk.Frame(win, padding=(12, 0, 12, 12))
        row.pack(fill="x")
        ttk.Button(row, text="Open the key page",
                   command=lambda: webbrowser.open("https://aistudio.google.com/apikey")).pack(side="left")
        ttk.Button(row, text="Use Google address and model", command=use).pack(side="left", padx=8)

