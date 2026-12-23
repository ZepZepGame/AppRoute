    # ---------- 9P/P1 + V13: بخش «جملات ذخیره‌شده» (میان‌بر مثل Ctrl+Shift+V -> پیست جمله) ----------
    def snip_build(self):
        """فقط وضعیت/هوک (بدون ویجت)؛ ویجت‌ها در snip_ui (359) موقع باز شدن Settings ساخته می‌شوند."""
        self.snip_path = os.path.join(SM_DIR, "snippets.json")
        self.snip = snip_normalize(atomic_read_json(self.snip_path, None))
        self.snip_hook = TextExpander(lambda m: self._bgq.put((self.log, (m,))))
        self._snip_job = None
        self._snip_text = ""
        self.o_snip = tk.BooleanVar(value=self.snip["enabled"])
        self.after(900, self.snip_apply)

    def snip_apply(self):
        if self._snip_job:
            self.after_cancel(self._snip_job)
            self._snip_job = None
        self.snip_hook.set_items(self.snip["items"])
        if not self.snip["enabled"]:
            self.snip_hook.stop()
            self.snip_say(fa_text('Off'))
            return
        err = self.snip_hook.start()
        if err == "busy":            # نسخه‌ی دیگر مسئول است؛ اگر بسته شد این یکی جایش را می‌گیرد
            self.snip_say(fa_text('Active in another instance of the program'))
            self._snip_job = self.after(5000, self.snip_apply)
        elif err:
            self.log(f"snippets: hook failed: {err}")
            self.snip_say(fa_text('Could not enable: {0}').format(err))
        else:
            self.snip_say(fa_text('On ({0} snippets)').format(len(self.snip['items'])))

    def snip_write(self):
        try:
            atomic_write_json(self.snip_path, self.snip)
            return True
        except OSError as e:
            messagebox.showerror("Saved phrases", fa_text('Not saved: {0}').format(e), parent=self)
            return False

    def snip_toggle(self):
        self.snip["enabled"] = bool(self.o_snip.get())
        self.snip_write()
        self.snip_apply()

    def snip_stop(self):
        if self._snip_job:
            self.after_cancel(self._snip_job)
            self._snip_job = None
        self.snip_hook.stop()

    def snip_reserved(self):
        """میان‌بریهایی که خود برنامه ثبت کرده (نمایش/مخفی، Hotkey هر برنامه، پر کردن فرم) تا جمله‌ها با آن‌ها تداخل نکنند."""
        out = [FILL_HOTKEY]
        for text in self.hk_binds().values():
            p = parse_hotkey(text)
            if p:
                out.append(p)
        return out

    def snip_record(self, parent, var):
        """پنجره‌ی کوچک «میان‌بر را بزن»: از کد کلید ویندوز (مستقل از زبان کیبورد) Ctrl/Alt/Shift + کلید را می‌خواند."""
        cap = tk.Toplevel(parent)
        cap.title("Record")
        cap.transient(parent)
        ttk.Label(cap, padding=18, justify="center",
                  text=fa_text('Press the hotkey (e.g. Ctrl+Shift+V; at least Ctrl or Alt).\nEsc = cancel')).pack()

        def on_key(e):
            if e.keysym == "Escape":
                cap.destroy()
                return "break"
            if e.keycode in (0x10, 0x11, 0x12, 0x5B, 0x5C, 0xA0, 0xA1, 0xA2, 0xA3, 0xA4, 0xA5):
                return "break"
            mods = (2 if e.state & 0x0004 else 0) | (1 if e.state & 0x20000 else 0) | (4 if e.state & 0x0001 else 0)
            text = format_hotkey(mods, e.keycode)
            if parse_hotkey(text) is not None:
                var.set(text)
                cap.destroy()
            return "break"
        cap.bind("<KeyPress>", on_key)
        cap.bind("<Escape>", lambda e: cap.destroy())
        cap.after(60, cap.focus_force)
        self._center(cap)
        self._modal(cap)

    def snip_dialog(self):
        dlg = tk.Toplevel(self)
        dlg.title("Saved phrases")
        dlg.transient(self)
        frm = ttk.Frame(dlg, padding=12)
        frm.pack(fill="both", expand=True)
        tree = ttk.Treeview(frm, columns=("hotkey", "trigger", "text"), show="headings", height=8, selectmode="browse")
        tree.heading("hotkey", text="Hotkey")
        tree.heading("trigger", text="Trigger")
        tree.heading("text", text="Phrase")
        tree.column("hotkey", width=130, stretch=False)
        tree.column("trigger", width=90, stretch=False)
        tree.column("text", width=330)
        tree.pack(fill="both", expand=True)
        ttk.Label(frm, wraplength=520, justify="left",
                  text=fa_text('Hotkey (e.g. Ctrl+Shift+V): pressing it pastes the saved snippet at once (selected text is replaced):')).pack(anchor="w", pady=(8, 2))
        row = ttk.Frame(frm)
        row.pack(fill="x")
        v_hot = tk.StringVar()
        ttk.Entry(row, textvariable=v_hot, width=26).pack(side="left")
        ttk.Button(row, text="Record...", command=lambda: self.snip_record(dlg, v_hot)).pack(side="left", padx=6)
        ttk.Label(frm, wraplength=520, justify="left",
                  text=fa_text('Typed trigger (optional, e.g. ;slm): typing it also pastes the snippet:')).pack(anchor="w", pady=(8, 2))
        v_trig = tk.StringVar()
        ttk.Entry(frm, textvariable=v_trig).pack(fill="x")
        ttk.Label(frm, text=fa_text('Snippet:')).pack(anchor="w", pady=(6, 2))
        txt = tk.Text(frm, width=60, height=6, wrap="word")
        txt.pack(fill="x")
        cur = {"id": None}

        def fill():
            tree.delete(*tree.get_children())
            for x in self.snip["items"]:
                tree.insert("", "end", iid=x["id"],
                            values=(x.get("hotkey", ""), x.get("trigger", ""), " ".join(x["text"].split())[:80]))

        def new():
            cur["id"] = None
            tree.selection_set(())
            v_hot.set("")
            v_trig.set("")
            txt.delete("1.0", "end")

        def pick(_e=None):
            sel = tree.selection()
            item = next((x for x in self.snip["items"] if sel and x["id"] == sel[0]), None)
            if item:
                cur["id"] = item["id"]
                v_hot.set(item.get("hotkey", ""))
                v_trig.set(item.get("trigger", ""))
                txt.delete("1.0", "end")
                txt.insert("1.0", item["text"])

        def save():
            hot, trig, text = v_hot.get().strip(), v_trig.get().strip(), txt.get("1.0", "end-1c")
            others = [x for x in self.snip["items"] if x["id"] != cur["id"]]
            err = snip_check(trig, text, others, hot, self.snip_reserved())
            if err:
                messagebox.showerror("Saved phrases", err, parent=dlg)
                return
            item = next((x for x in self.snip["items"] if x["id"] == cur["id"]), None)
            if item is None:
                item = {"id": uuid.uuid4().hex[:8]}
                self.snip["items"].append(item)
            item.update(hotkey=hot, trigger=trig, text=text)
            if self.snip_write():
                self.snip_apply()
                fill()
                new()

        def delete():
            if not cur["id"] or not messagebox.askyesno("Saved phrases", fa_text('Delete this snippet?'), parent=dlg):
                return
            self.snip["items"] = [x for x in self.snip["items"] if x["id"] != cur["id"]]
            if self.snip_write():
                self.snip_apply()
                fill()
                new()

        bar = ttk.Frame(frm)
        bar.pack(fill="x", pady=(10, 0))
        for label, cmd in (("New", new), ("Save", save), ("Delete", delete)):
            ttk.Button(bar, text=label, command=cmd).pack(side="left", padx=(0, 4))
        ttk.Button(bar, text="Close", command=dlg.destroy).pack(side="right")
        tree.bind("<<TreeviewSelect>>", pick)
        fill()
        self._center(dlg)
        self._modal(dlg)
