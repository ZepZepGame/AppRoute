    # ---------- NM1: چت کوتاه داخل Mini (جواب کنار کادر، تدریجی) ----------
    FA_UI.setdefault("Answer copied", "جواب کپی شد")

    def mini_chat_build(self, parent):
        """فقط نوار افقی (نوار چپ/راست باریک است). وضعیت در self._mchat می‌ماند تا با ساخت دوباره‌ی تب گم نشود."""
        th = self.mini.theme
        st = self.__dict__.setdefault("_mchat", {"answer": "", "shown": 0, "busy": False,
                                                 "job": None, "var": tk.StringVar(master=self)})
        ent = EditEntry(parent, st["var"], width=34)
        ent.pack(side="left", padx=(8, 4), pady=3)
        ent.bind("<Button-1>", lambda e: self.mini_chat_focus(True, ent), add="+")
        ent.bind("<Return>", lambda e: self.mini_chat_send())
        ent.bind("<Escape>", lambda e: self.mini_chat_focus(False))
        ent.bind("<FocusOut>", lambda e: self.mini_chat_focus(False), add="+")
        lab = tk.Label(parent, bg=th["bg"], fg=th["fg"], anchor="w", cursor="hand2", width=1,
                       font=(ui_font_family(), 10))
        lab.pack(side="left", fill="both", expand=True, padx=4)
        lab.bind("<Button-1>", lambda e: self.mini_chat_copy())
        self._mchat_lbl = lab
        self.mini_chat_sync()
        st["shown"] = len(st["answer"])             # ساخت دوباره‌ی نوار: بدون نمایش تدریجی از اول
        lab.bind("<Configure>", lambda e: self.mini_chat_show(), add="+")
        self.mini_chat_show()

    def mini_chat_focus(self, on, entry=None):
        """نوار Mini فوکوس نمی‌گیرد (NOACTIVATE)؛ فقط هنگام تایپ موقتا برداشته می‌شود."""
        if IS_WIN and self.mini_active():
            try:
                import ctypes
                u32 = ctypes.WinDLL("user32")
                hwnd = ctypes.c_void_p(self.mini._hwnd())
                get = getattr(u32, "GetWindowLongPtrW", None) or u32.GetWindowLongW
                setl = getattr(u32, "SetWindowLongPtrW", None) or u32.SetWindowLongW
                get.restype, get.argtypes = ctypes.c_ssize_t, [ctypes.c_void_p, ctypes.c_int]
                setl.restype, setl.argtypes = ctypes.c_ssize_t, [ctypes.c_void_p, ctypes.c_int, ctypes.c_ssize_t]
                ex = get(hwnd, -20)
                setl(hwnd, -20, ex & ~MINI_EX_NOACTIVATE if on else ex | MINI_EX_NOACTIVATE)
                if on:
                    u32.SetForegroundWindow.argtypes = [ctypes.c_void_p]
                    u32.SetForegroundWindow(hwnd)
            except (OSError, AttributeError, tk.TclError) as e:
                self.log(f"mini chat focus: {type(e).__name__}")
        if on and entry is not None:
            entry.after(30, lambda: entry.winfo_exists() and entry.focus_force())

    def mini_chat_send(self):
        """همان گفتگوی تب AI: پیام و جواب آنجا هم دیده می‌شود و در تاریخچه ثبت می‌شود."""
        st = self._mchat
        text = st["var"].get().strip()
        if not text or self.tc_busy:
            return "break"
        if self.ai_chat_submit({"role": "user", "text": text, "shown": text}):
            st["var"].set("")
        else:
            self.mini_toast(self.tc_note.cget("text"))
        return "break"

    def mini_chat_sync(self, restart=False):
        """وضعیت کادر Mini را از گفتگوی مشترک می‌گیرد."""
        st = getattr(self, "_mchat", None)
        if st is None:
            return
        if self.tc_busy:
            answer = self.tc_answer
        else:
            last = self.tc_turns[-1] if self.tc_turns else {}
            answer = self.tc_error or (last.get("text", "") if last.get("role") == "assistant" else "")
        st["busy"], st["answer"] = self.tc_busy, answer
        if restart or st["shown"] > len(answer):
            st["shown"] = 0
        self.mini_chat_show()
        self.mini_chat_pump()

    def mini_chat_pump(self):
        """نمایش تدریجی: هر 30ms چند نویسه‌ی دیگر."""
        st = self._mchat
        if st["job"] is None:
            st["job"] = self.after(30, self.mini_chat_step)

    def mini_chat_step(self):
        st = self._mchat
        st["job"] = None
        left = len(st["answer"]) - st["shown"]
        if left > 0:
            st["shown"] += max(2, left // 40)
            self.mini_chat_show()
            self.mini_chat_pump()

    def mini_chat_show(self):
        st, lab = self._mchat, getattr(self, "_mchat_lbl", None)
        try:
            if lab is None or not lab.winfo_exists():
                return
            text = " ".join(st["answer"][:st["shown"]].split())
            fit = max(20, lab.winfo_width() // 8)
            if len(text) > fit:
                text = "\u2026" + text[-fit:]
            rtl = has_rtl(text)
            if rtl:
                text = RTL_RLE + text + RTL_PDF
            lab.configure(text=text or ("\u2026" if st["busy"] else ""), anchor="e" if rtl else "w")
        except tk.TclError:
            pass

    def mini_chat_new(self):
        if not self.tc_busy:
            self.ai_chat_new()
            st = getattr(self, "_mchat", None)
            if st:
                st["var"].set("")

    def mini_chat_copy(self):
        st = getattr(self, "_mchat", None)
        if st and st["answer"]:
            self.clipboard_clear()
            self.clipboard_append(st["answer"])
            self.mini_toast("Answer copied")

