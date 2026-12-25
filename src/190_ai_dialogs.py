class QuestionsDialog(tk.Toplevel):
    """8.11: ویرایش سؤال‌ها و ترکیب پنل. on_save(menu, questions) فقط بعد از اعتبارسنجی موفق صدا زده می‌شه."""
    BUTTONS = ("Left", "Middle", "Right", "None")
    HINT = ("جای () داخل متن سؤال با متن انتخاب‌شده (یا «عکس پیوست») عوض می‌شه؛ اگه () نباشه متن ته سؤال میاد. "
            "دکمه‌ی None یعنی سؤال فقط از لیست پنل انتخاب می‌شه.")

    def __init__(self, master, menu, questions, on_save, menu_first=False, profiles=()):
        self.profiles = [(p["id"], p["name"]) for p in profiles]
        super().__init__(master)
        self.title("AI questions")
        self.transient(master)
        self.minsize(760, 440)
        self.on_save = on_save
        self.menu = dict(menu if isinstance(menu, dict) else AI_MENU)
        self.items = [dict(q) for q in questions if isinstance(q, dict)]
        self.cur = None            # -1 = پنل، i = سؤال i
        self.v_name = tk.StringVar()
        self.v_mods = {k: tk.BooleanVar() for k in ("ctrl", "alt", "shift")}
        self.v_btn = tk.StringVar()

        body = ttk.Frame(self, padding=10)
        body.pack(fill="both", expand=True)
        body.columnconfigure(1, weight=1)
        body.rowconfigure(0, weight=1)
        left = ttk.Frame(body)
        left.grid(row=0, column=0, sticky="ns", padx=(0, 10))
        self.lb = tk.Listbox(left, width=34, height=14, exportselection=False, activestyle="none")
        self.lb.pack(side="top", fill="y", expand=True)
        bar = ttk.Frame(left)
        bar.pack(fill="x", pady=(6, 0))
        for text, cmd, width in (("Add", self.add, 6), ("Delete", self.remove, 7),
                                 ("▲", lambda: self.move(-1), 3), ("▼", lambda: self.move(1), 3)):
            ttk.Button(bar, text=text, width=width, command=cmd).pack(side="left", padx=(0, 3))

        right = ttk.Frame(body)
        right.grid(row=0, column=1, sticky="nsew")
        right.columnconfigure(1, weight=1)
        right.rowconfigure(1, weight=1)
        ttk.Label(right, text="Name").grid(row=0, column=0, sticky="nw", padx=(0, 8), pady=3)
        self.e_name = ttk.Entry(right, textvariable=self.v_name)
        self.e_name.grid(row=0, column=1, sticky="ew", pady=3)
        ttk.Label(right, text="Text").grid(row=1, column=0, sticky="nw", padx=(0, 8), pady=3)
        self.t_text = tk.Text(right, height=7, wrap="word", font=(ui_font_family(self), 10))
        self.t_text.grid(row=1, column=1, sticky="nsew", pady=3)
        ttk.Label(right, foreground="#666666", wraplength=440, justify="left", text=hint_text(self.HINT)).grid(
            row=2, column=1, sticky="w")
        combo = ttk.LabelFrame(right, text="Shortcut (modifier + mouse button)", padding=8)
        combo.grid(row=3, column=0, columnspan=2, sticky="ew", pady=(10, 0))
        for key, name in (("ctrl", "Ctrl"), ("alt", "Alt"), ("shift", "Shift")):
            ttk.Checkbutton(combo, text=name, variable=self.v_mods[key]).pack(side="left", padx=(0, 8))
        self.cb_btn = ttk.Combobox(combo, textvariable=self.v_btn, values=self.BUTTONS, state="readonly", width=9)
        self.cb_btn.pack(side="left", padx=(0, 8))
        ttk.Button(combo, text="Record...", command=self.record).pack(side="left")
        self.err = ttk.Label(right, foreground="#b3261e", wraplength=460, justify="left")
        self.err.grid(row=4, column=0, columnspan=2, sticky="w", pady=(8, 0))
        ttk.Label(right, text="AI profile").grid(row=5, column=0, sticky="w", padx=(0, 8), pady=3)
        self.cb_prof = ttk.Combobox(right, state="readonly", values=["(Active profile)"] + [n for _, n in self.profiles])
        self.cb_prof.grid(row=5, column=1, sticky="w", pady=3)
        foot = ttk.Frame(self, padding=(10, 0, 10, 10))
        foot.pack(fill="x")
        ttk.Button(foot, text="Save", command=self.save).pack(side="right")
        ttk.Button(foot, text="Cancel", command=self.destroy).pack(side="right", padx=(0, 4))

        self.lb.bind("<<ListboxSelect>>", self.on_select)
        self.bind("<Escape>", lambda e: self.destroy())
        self.refresh(-1 if menu_first or not self.items else 0)
        self.grab_set()

    def rows(self):
        out = [f"★ Panel   [{combo_label(self.menu)}]"]
        out += [f"{str(q.get('name') or q.get('text') or '?')[:22]}   [{combo_label(q)}]" for q in self.items]
        return out

    def refresh(self, select):
        self.lb.delete(0, "end")
        for row in self.rows():
            self.lb.insert("end", row)
        self.show(select)

    def show(self, idx):
        self.cur = idx
        panel = idx == -1
        item = self.menu if panel else self.items[idx]
        self.lb.selection_clear(0, "end")
        self.lb.selection_set(idx + 1)
        self.lb.see(idx + 1)
        self.e_name.config(state="normal")
        self.v_name.set(fa_text('(Panel — shows the question list)') if panel else str(item.get("name") or ""))
        self.e_name.config(state="disabled" if panel else "normal")
        self.t_text.config(state="normal")
        self.t_text.delete("1.0", "end")
        if not panel:
            self.t_text.insert("1.0", str(item.get("text") or ""))
        self.t_text.config(state="disabled" if panel else "normal")
        for key, var in self.v_mods.items():
            var.set(bool(item.get(key)))
        self.v_btn.set({0: "Left", 1: "Middle", 2: "Right"}.get(item.get("button"), "None"))
        self.cb_btn.config(values=self.BUTTONS[:3] if panel else self.BUTTONS)
        ids = [i for i, _ in self.profiles]
        self.cb_prof.config(state="readonly")
        self.cb_prof.current(ids.index(item["profile"]) + 1 if not panel and item.get("profile") in ids else 0)
        if panel:
            self.cb_prof.config(state="disabled")
        self.err.config(text="")

    def commit(self):
        """مقدارهای فرم -> آیتم فعلی."""
        if self.cur is None:
            return
        panel = self.cur == -1
        item = self.menu if panel else self.items[self.cur]
        if not panel:
            item["name"] = self.v_name.get().strip()
            item["text"] = self.t_text.get("1.0", "end").strip()
            n = self.cb_prof.current()
            item["profile"] = self.profiles[n - 1][0] if n > 0 else ""
        for key, var in self.v_mods.items():
            item[key] = bool(var.get())
        item["button"] = {"Left": 0, "Middle": 1, "Right": 2}.get(self.v_btn.get(), -1)

    def on_select(self, _e=None):
        sel = self.lb.curselection()
        if sel and sel[0] - 1 != self.cur:
            new = sel[0] - 1
            self.commit()
            self.refresh(new)

    def add(self):
        self.commit()
        self.items.append({"id": uuid.uuid4().hex[:8], "name": "", "text": "", "ctrl": False, "alt": False,
                           "shift": False, "button": -1})
        self.refresh(len(self.items) - 1)
        self.t_text.focus_set()

    def remove(self):
        if self.cur is None or self.cur < 0:
            self.err.config(text=fa_text('The panel cannot be removed; only change its shortcut.'))
            return
        del self.items[self.cur]
        self.refresh(min(self.cur, len(self.items) - 1) if self.items else -1)

    def move(self, step):
        self.commit()
        if self.cur is None or self.cur < 0 or not 0 <= self.cur + step < len(self.items):
            return
        j = self.cur + step
        self.items[self.cur], self.items[j] = self.items[j], self.items[self.cur]
        self.refresh(j)

    def conflict_with(self, c):
        """اسم پنل/سؤال دیگه‌ای که همین ترکیب رو داره، وگرنه ""."""
        key = combo_key(c)
        others = [("Panel", self.menu)] + [(str(q.get("name") or "?"), q) for q in self.items]
        for i, (name, other) in enumerate(others):
            if i - 1 != self.cur and other.get("button") in (0, 1, 2) and combo_key(other) == key:
                return name
        return ""

    def record(self):
        """ضبط ترکیب: کلیدهای کمکی رو نگه می‌داره و یه دکمه‌ی موس رو توی کادر می‌زنه."""
        if self.cur is None:
            return
        win = tk.Toplevel(self)
        win.title("Record shortcut")
        win.transient(self)
        pad = tk.Label(win, width=46, height=7, relief="groove", background="#f5f7fa", cursor="hand2",
                       text=fa_text('Hold Ctrl / Alt / Shift\nand click one of the mouse buttons here.\n(Esc = cancel)'))
        pad.pack(padx=16, pady=16)

        def close():
            win.destroy()
            self.grab_set()

        def pressed(e):
            button = {1: 0, 2: 1, 3: 2}.get(e.num)
            if button is None:
                return
            ctrl, alt, shift = held_mods(e)
            close()
            for var, val in zip(self.v_mods.values(), (ctrl, alt, shift)):
                var.set(val)
            self.v_btn.set(("Left", "Middle", "Right")[button])
            self.commit()
            self.refresh(self.cur)
            if not (ctrl or alt or shift):
                self.err.config(text=fa_text('It does not work without Ctrl/Alt/Shift; record again.'))
            else:
                other = self.conflict_with(self.menu if self.cur == -1 else self.items[self.cur])
                if other:
                    self.err.config(text=fa_text('Warning: this shortcut is the same as "{0}".').format(other))
        pad.bind("<ButtonPress>", pressed)
        win.bind("<Escape>", lambda e: close())
        win.protocol("WM_DELETE_WINDOW", close)
        win.grab_set()
        pad.focus_set()

    def save(self):
        self.commit()
        menu, questions, err, bad = validate_questions(self.menu, self.items)
        if err:
            self.refresh(self.cur if bad is None else bad)
            self.err.config(text=err)
            return
        self.on_save(menu, questions)
        self.destroy()


class AIHistoryWindow(tk.Toplevel):
    """8.12: پنجره‌ی تاریخچه: جستجو، نمایش، کپی، حذف، Export."""
    def __init__(self, master, hist):
        super().__init__(master)
        self.title("AI history")
        self.hist, self.rows = hist, []
        self.minsize(800, 460)
        self.geometry("940x560")
        self.v_q = tk.StringVar()
        top = ttk.Frame(self, padding=(10, 10, 10, 0))
        top.pack(fill="x")
        ttk.Label(top, text="Search").pack(side="left", padx=(0, 6))
        entry = ttk.Entry(top, textvariable=self.v_q)
        entry.pack(side="left", fill="x", expand=True)
        self.count = ttk.Label(top, foreground="#666666")
        self.count.pack(side="right", padx=(8, 0))

        body = ttk.PanedWindow(self, orient="horizontal")
        body.pack(fill="both", expand=True, padx=10, pady=8)
        left, right = ttk.Frame(body), ttk.Frame(body)
        body.add(left, weight=2)
        body.add(right, weight=3)
        self.tree = ttk.Treeview(left, columns=("when", "app", "name"), show="headings", selectmode="extended")
        for col, title, width in (("when", "When", 110), ("app", "App", 90), ("name", "Question", 190)):
            self.tree.heading(col, text=title)
            self.tree.column(col, width=width, stretch=col == "name")
        vsb = ttk.Scrollbar(left, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=vsb.set)
        self.tree.pack(side="left", fill="both", expand=True)
        vsb.pack(side="right", fill="y")
        fam = ui_font_family(self)
        self.view = tk.Text(right, wrap="word", relief="flat", padx=8, pady=6, font=(fam, 10), state="disabled")
        vs2 = ttk.Scrollbar(right, orient="vertical", command=self.view.yview)
        self.view.configure(yscrollcommand=vs2.set)
        self.view.pack(side="left", fill="both", expand=True)
        vs2.pack(side="right", fill="y")
        self.view.tag_configure("rtl", justify="right")
        self.view.tag_configure("head", font=(fam, 12, "bold"))
        self.view.tag_configure("bold", font=(fam, 10, "bold"))
        self.view.tag_configure("code", font=("Consolas", 10), background="#edf2f7")
        self.view.tag_configure("ask", foreground="#2b6cb0")
        self.view.tag_configure("meta", foreground="#718096")
        rtl_bind(self.view, self.show)

        bar = ttk.Frame(self, padding=(10, 0, 10, 10))
        bar.pack(fill="x")
        for text, cmd in (("Copy answer", self.copy_answer), ("Copy all", self.copy_all), ("Delete", self.delete),
                          ("Delete all", self.delete_all), ("Export...", self.export)):
            ttk.Button(bar, text=text, command=cmd).pack(side="left", padx=(0, 4))
        self.note = ttk.Label(bar, foreground="#666666")
        self.note.pack(side="left", padx=8)
        ttk.Button(bar, text="Close", command=self.destroy).pack(side="right")

        self.v_q.trace_add("write", lambda *a: self.refresh())
        self.tree.bind("<<TreeviewSelect>>", lambda e: self.show())
        self.tree.bind("<Delete>", lambda e: self.delete())
        self.bind("<Escape>", lambda e: self.destroy())
        self.refresh()
        entry.focus_set()

    def refresh(self):
        keep = set(self.tree.selection())
        self.rows = self.hist.search(self.v_q.get())
        self.tree.delete(*self.tree.get_children())
        for e in self.rows:
            when = time.strftime("%Y-%m-%d %H:%M", time.localtime(e.get("updated") or 0))
            self.tree.insert("", "end", iid=e["id"], values=(when, e.get("app") or "", e.get("name") or ""))
        keep = [i for i in keep if self.tree.exists(i)]
        if keep:
            self.tree.selection_set(keep)
        elif self.rows:
            self.tree.selection_set(self.rows[0]["id"])
        self.count.config(text=fa_text('{0} chats').format(len(self.rows)))
        self.show()

    def picked(self):
        """گفتگوهای انتخاب‌شده (به ترتیب لیست)."""
        sel = set(self.tree.selection())
        return [e for e in self.rows if e["id"] in sel]

    def show(self):
        v = self.view
        v.config(state="normal")
        v.delete("1.0", "end")
        sel = self.picked()
        if len(sel) == 1:
            e = sel[0]
            when = time.strftime("%Y-%m-%d %H:%M", time.localtime(e.get("time") or 0))
            v.insert("end", f"{e.get('app') or '?'} · {when}\n", ("meta",))
            if e.get("title"):
                v.insert("end", f"{e['title']}\n", ("meta", "rtl") if is_rtl(e["title"]) else ("meta",))
            if e.get("source"):
                v.insert("end", "\n" + e["source"] + "\n", ("rtl",) if is_rtl(e["source"]) else ())
            elif e.get("image"):
                v.insert("end", fa_text('\n[an image was attached — not saved]\n'), ("meta",))
            v.insert("end", "\n")
            for t in e.get("turns") or []:
                text = str(t.get("text") or "")
                if t.get("role") == "user":
                    rtl_insert(v, text, ("ask",))
                elif has_rtl(text):
                    rtl_insert(v, text)
                    v.insert("end", "\n")
                else:
                    for part, tags in md_segments(text):
                        v.insert("end", part, tags)
                    v.insert("end", "\n")
        elif len(sel) > 1:
            v.insert("end", fa_text('{0} chats selected.').format(len(sel)), ("meta",))
        v.config(state="disabled")

    def put_clipboard(self, text, what):
        self.clipboard_clear()
        self.clipboard_append(text)
        self.note.config(text=fa_text('{0} copied.').format(what))

    def copy_answer(self):
        sel = self.picked()
        answer = next((t.get("text") for e in sel[:1] for t in reversed(e.get("turns") or [])
                       if t.get("role") == "assistant"), "")
        if answer:
            self.put_clipboard(answer, fa_text('Answer'))

    def copy_all(self):
        sel = self.picked()
        if sel:
            self.put_clipboard(history_export_text(sel), fa_text('Chat'))

    def delete(self):
        sel = self.picked()
        if sel and messagebox.askyesno("Delete", fa_text('Delete {0} chats?').format(len(sel)), parent=self):
            self.hist.delete([e["id"] for e in sel])
            self.refresh()

    def delete_all(self):
        if self.hist.search("") and messagebox.askyesno(
                "Delete all", fa_text('Delete all history? This cannot be undone.'), parent=self, default="no"):
            self.hist.clear()
            self.refresh()

    def export(self):
        sel = self.picked() or self.rows
        if not sel:
            return
        path = filedialog.asksaveasfilename(parent=self, defaultextension=".txt", initialfile="ai_history.txt",
                                            filetypes=[("Text", "*.txt"), ("JSON", "*.json")])
        if not path:
            return
        try:
            with open(path, "w", encoding="utf-8") as f:
                if path.lower().endswith(".json"):
                    json.dump({"version": 1, "items": sel}, f, ensure_ascii=False, indent=2)
                else:
                    f.write(history_export_text(sel))
            self.note.config(text=fa_text('{0} chats exported.').format(len(sel)))
        except OSError as e:
            messagebox.showerror("Export", str(e), parent=self)


class WrapBar(ttk.Frame):
    """نوار دکمه‌ها: وقتی پنجره باریک شد گروه‌های دکمه خودشون می‌رن ردیف بعد (هیچ دکمه‌ای بیرون کادر نمی‌مونه).
    هر گروه یه Frame جداست؛ جداکننده‌ی عمودی فقط وقتی گروه اول ردیف نیست نشون داده می‌شه."""
    SEP_W = 18          # عرض تقریبی جداکننده + فاصله‌هاش

    def __init__(self, master):
        super().__init__(master)
        self._groups = []          # [(frame, separator)]  -- همه‌ی گروه‌ها، ترتیب ثابت
        self._hidden = set()       # N15: گروه‌هایی که الان مخفی‌اند (ترتیب بقیه دست‌نخورده می‌ماند)
        self._width = -1
        self.fill_gaps = False     # True = هر گروه در اولین ردیفی که جا دارد بنشیند (جای خالی پر شود)
        self._layout_sig = self._layout_job = None
        self.bind("<Configure>", self._on_configure)

    def add_group(self):
        fr = ttk.Frame(self)
        sep = ttk.Separator(fr, orient="vertical")
        self._groups.append((fr, sep))
        fr.bind("<Configure>", self._later, add="+")     # اندازه‌ی گروه عوض شد (مثلا متن پیشرفت)
        return fr

    def set_group_visible(self, fr, visible):
        """N15: مخفی/نمایش یک گروه بدون به‌هم‌ریختن ترتیب بقیه (مثلا دکمه‌هایی که فقط با انتخاب یک ردیف معنی دارند)."""
        if visible:
            self._hidden.discard(fr)
        else:
            self._hidden.add(fr)
        self.relayout()

    def _on_configure(self, e):
        if e.width != self._width:
            self._width = e.width
            self.after_idle(self.relayout)

    def _later(self, _e=None):
        if not self._layout_job:
            self._layout_job = self.after_idle(self.relayout)

    def relayout(self):
        """چیدمان روان با place: پهنای یک ردیف روی ردیف‌های دیگر اثر ندارد (ستون مشترک نداریم)."""
        self._layout_job = None
        width = self.winfo_width()
        if width <= 1 or not self._groups:
            return
        rows = []                          # [[پهنای پرشده, [(fr, sep, x, جداکننده؟, ارتفاع)]]]
        widest = 1
        for fr, sep in self._groups:
            if fr in self._hidden:        # N15: گروه مخفی کلا رد می‌شود (جایش را بقیه می‌گیرند)
                continue
            own = fr.winfo_reqwidth() - (self.SEP_W if sep.winfo_manager() else 0)
            widest = max(widest, own)
            pool = rows if self.fill_gaps else rows[-1:]
            row = next((r for r in pool if r[0] + self.SEP_W + own <= width), None)
            if row is None:
                row = [0, []]
                rows.append(row)
            lead = bool(row[1])
            row[1].append((fr, sep, row[0], lead, fr.winfo_reqheight()))
            row[0] += own + (self.SEP_W if lead else 0)
        sig = (tuple((str(f), x, lead, h, n) for n, r in enumerate(rows) for f, _s, x, lead, h in r[1]), widest)
        if sig == self._layout_sig:
            return
        self._layout_sig = sig
        for fr, _sep in self._groups:
            if fr in self._hidden:
                fr.place_forget()
        y = 0
        for _used, members in rows:
            height = max(m[4] for m in members)
            for fr, sep, x, lead, h in members:
                if lead and not sep.winfo_manager():
                    kids = fr.pack_slaves()
                    sep.pack(side="left", fill="y", padx=8, **({"before": kids[0]} if kids else {}))
                elif not lead and sep.winfo_manager():
                    sep.pack_forget()
                fr.place(x=x, y=y + 2 + (height - h) // 2)
            y += height + 4
        self.configure(width=widest, height=max(y, 1))


