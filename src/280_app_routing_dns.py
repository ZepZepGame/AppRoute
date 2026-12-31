    # ---------- 7.12: Routing & DNS ----------
    def routing_apply(self):
        """بعد از ذخیره‌ی routing: اگه تونل زنده هست همون لحظه اعمال می‌شه (ری‌استارت سریع هسته)."""
        with self.tstore.lock:
            rt = self.tstore.data.get("routing") or {}
            n_rules, n_sets = len(rt.get("rules") or []), len(rt.get("rule_sets") or [])
        self.log(f"routing: saved ({n_rules} rules, {n_sets} rule sets, strategy={rt.get('domain_strategy') or 'default'})")
        wide = self.wide_rules_sig()
        if wide or self.core.running():
            try:
                if (wide or self.tunnel_live or self.guards_active() or self.tunnel_all_on() or self.lockdown_on()
                        or self.monitor_wanted() or getattr(self, "_connected", False)):
                    self.tunnel_sync()
                else:
                    self.tunnel_drop()
                self.tun_status.config(text=fa_text('Routing & DNS applied (core restarted)'))
            except ProxyError as e:
                self.log(f"routing: apply failed: {e}")
                messagebox.showerror("Routing & DNS", str(e), parent=self)
        else:
            self.tun_status.config(text=fa_text('Routing & DNS saved (applies at the next tunnel start)'))

    def routing_dialog(self):
        with self.tstore.lock:
            work = json.loads(json.dumps(self.tstore.data.get("routing") or {}))
        for k, v in ROUTING_DEFAULTS.items():
            work.setdefault(k, json.loads(json.dumps(v)))
        dlg = tk.Toplevel(self)
        dlg.title("Routing & DNS")
        dlg.transient(self)
        nb = ttk.Notebook(dlg)
        nb.pack(fill="both", expand=True, padx=10, pady=(10, 0))
        grey = "#666666"

        # ---- تب DNS ----
        pg = ttk.Frame(nb, padding=12)
        nb.add(pg, text=" DNS ")
        pg.columnconfigure(1, weight=1)
        inv = {v: k for k, v in DNS_STRATEGY_LABELS.items()}
        v_remote = tk.StringVar()
        v_local = tk.StringVar()
        v_strat = tk.StringVar()
        v_lan = tk.BooleanVar()

        def load_dns():
            v_remote.set(work["dns_remote"])
            v_local.set(work["dns_local"])
            v_strat.set(DNS_STRATEGY_LABELS.get(work["domain_strategy"], DNS_STRATEGY_LABELS[""]))
            v_lan.set(bool(work["bypass_lan"]))

        def gather():
            work["dns_remote"] = v_remote.get().strip()
            work["dns_local"] = v_local.get().strip()
            work["domain_strategy"] = inv.get(v_strat.get(), "")
            work["bypass_lan"] = bool(v_lan.get())
        load_dns()
        ttk.Label(pg, text="Remote DNS (via tunnel)").grid(row=0, column=0, sticky="w", pady=4, padx=(0, 10))
        ttk.Combobox(pg, textvariable=v_remote, values=list(DNS_REMOTE_PRESETS), width=46).grid(row=0, column=1, sticky="ew", pady=4)
        ttk.Label(pg, text="Local DNS (direct / LAN)").grid(row=1, column=0, sticky="w", pady=4, padx=(0, 10))
        ttk.Combobox(pg, textvariable=v_local, values=list(DNS_LOCAL_PRESETS), width=46).grid(row=1, column=1, sticky="ew", pady=4)
        ttk.Label(pg, text="Domain strategy").grid(row=2, column=0, sticky="w", pady=4, padx=(0, 10))
        ttk.Combobox(pg, textvariable=v_strat, values=[DNS_STRATEGY_LABELS[k] for k in DNS_STRATEGIES], state="readonly",
                     width=46).grid(row=2, column=1, sticky="ew", pady=4)
        ttk.Checkbutton(pg, variable=v_lan, text="Bypass LAN / private (127.0.0.0/8, 10/8, 172.16/12, 192.168/16, ::1, fc00::/7 ...)"
                        ).grid(row=3, column=0, columnspan=2, sticky="w", pady=(8, 2))
        ttk.Label(pg, foreground=grey, wraplength=560, justify="left",
                  text=fa_text('Remote DNS resolves the domains of tunneled programs through their own account (https:// = DoH, tls:// = DoT, udp:// or tcp://). Local DNS is for local domains (.local / .lan) and the DNS servers themselves (system = Windows DNS). Domain strategy sets whether A or AAAA records are resolved; Default behaves as before.')).grid(
            row=4, column=0, columnspan=2, sticky="w", pady=(8, 0))

        def reset_dns():
            for k in ("dns_remote", "dns_local", "domain_strategy", "bypass_lan"):
                work[k] = ROUTING_DEFAULTS[k]
            load_dns()
        ttk.Button(pg, text="Reset DNS defaults", command=reset_dns).grid(row=5, column=0, sticky="w", pady=(10, 0))

        def table(parent, cols, height=9):
            box = ttk.Frame(parent)
            box.pack(fill="both", expand=True, pady=4)
            tv = ttk.Treeview(box, columns=[c[0] for c in cols], show="headings", selectmode="extended", height=height)
            for cid, title, width in cols:
                tv.heading(cid, text=title)
                tv.column(cid, width=width, minwidth=30, stretch=cid in ("value", "url"))
            vsb = ttk.Scrollbar(box, orient="vertical", command=tv.yview)
            hsb = ttk.Scrollbar(box, orient="horizontal", command=tv.xview)
            tv.configure(yscrollcommand=vsb.set, xscrollcommand=hsb.set)
            tv.grid(row=0, column=0, sticky="nsew")
            vsb.grid(row=0, column=1, sticky="ns")
            hsb.grid(row=1, column=0, sticky="ew")
            box.rowconfigure(0, weight=1)
            box.columnconfigure(0, weight=1)
            return tv

        def sel(tv):
            return sorted(int(i) for i in tv.selection())

        # ---- تب Rules ----
        rp = ttk.Frame(nb, padding=8)
        nb.add(rp, text=" Rules ")
        ttk.Label(rp, foreground=grey, wraplength=640, justify="left",
                  text=fa_text('Rules apply in order (top = higher priority). "Apply to" picks which traffic a rule matches. proxy = through the program\'s account (other traffic: the System tunnel or default account), direct = direct, block = cut. Double-click = edit.')).pack(anchor="w")
        rt = table(rp, (("n", "#", 36), ("type", "Type", 110), ("value", "Value", 300), ("action", "Action", 70),
                        ("scope", "Apply to", 140), ("note", "Note", 140)))

        scope_labels = {"tunneled": "Tunneled programs", "apps": "Selected programs", "all": "Whole system",
                        "account": "Selected accounts"}
        by_label = {v: k for k, v in scope_labels.items()}
        pickable = [it for it in self.items if self.inst_on(it) or any(self.tunnel_entries(it).values())]
        names = {it["id"]: it["name"] for it in self.items}

        accounts = list(self.tstore.accounts)
        acc_names = {a["id"]: a.get("name") or a["id"] for a in accounts}

        def scope_text(r):
            sc = r.get("scope") or "tunneled"
            if sc == "account":
                got = [acc_names[i] for i in r.get("accounts") or [] if i in acc_names]
                return fa_text(", ").join(got) if got else fa_text("No account (rule is off)")
            if sc != "apps":
                return fa_text(scope_labels[sc])
            got = [names[i] if i in names else traffic_app_name(i[4:]) for i in r.get("apps") or []
                   if i in names or i.startswith("exe:")]                 # TR1
            return fa_text(", ").join(got) if got else fa_text("No program (rule is off)")

        def shared_exe(ids):
            """RL11: برنامه‌هایی که exe مشترک دارند و با مسیر جدا نمی‌شوند."""
            ent = {it["id"]: {p.lower() for v in self.tunnel_entries(it).values() for p in v} for it in pickable}
            own = set().union(*[ent.get(i, set()) for i in ids
                                if not any(it["id"] == i and self.inst_on(it) for it in pickable)])
            return [names[i] for i, e in ent.items() if i not in ids and e & own]

        def refresh_rules(select=()):
            rt.delete(*rt.get_children())
            for i, r in enumerate(work["rules"]):
                rt.insert("", "end", iid=str(i), values=(i + 1, r.get("type"), r.get("value"), r.get("action"), scope_text(r), r.get("note", "")))
            for i in select:
                if rt.exists(str(i)):
                    rt.selection_add(str(i))

        def ask_rule(rule):
            sub = tk.Toplevel(dlg)
            sub.title("Routing rule")
            sub.transient(dlg)
            f = ttk.Frame(sub, padding=12)
            f.pack(fill="both", expand=True)
            f.columnconfigure(1, weight=1)
            vt = tk.StringVar(value=rule.get("type", "domain_suffix"))
            va = tk.StringVar(value=rule.get("action", "proxy"))
            vn = tk.StringVar(value=rule.get("note", ""))
            ttk.Label(f, text="Type").grid(row=0, column=0, sticky="w", pady=3, padx=(0, 10))
            ttk.Combobox(f, textvariable=vt, values=list(CUSTOM_RULE_FIELDS), state="readonly", width=20).grid(
                row=0, column=1, sticky="w", pady=3)
            hl = ttk.Label(f, foreground=grey, wraplength=440, justify="left")
            hl.grid(row=1, column=0, columnspan=2, sticky="w")
            ttk.Label(f, text="Value").grid(row=2, column=0, sticky="nw", pady=3, padx=(0, 10))
            tx = tk.Text(f, height=5, width=48, undo=True)
            tx.grid(row=2, column=1, sticky="ew", pady=3)
            tx.insert("1.0", str(rule.get("value", "")))
            ttk.Label(f, text="Action").grid(row=3, column=0, sticky="w", pady=3, padx=(0, 10))
            ttk.Combobox(f, textvariable=va, values=list(CUSTOM_RULE_ACTIONS), state="readonly", width=12).grid(
                row=3, column=1, sticky="w", pady=3)
            ttk.Label(f, text="Note").grid(row=4, column=0, sticky="w", pady=3, padx=(0, 10))
            EditEntry(f, vn, width=48).grid(row=4, column=1, sticky="ew", pady=3)
            vs = tk.StringVar(value=scope_labels[rule.get("scope") or "tunneled"])
            ttk.Label(f, text="Apply to").grid(row=5, column=0, sticky="w", pady=3, padx=(0, 10))
            ttk.Combobox(f, textvariable=vs, values=list(scope_labels.values()), state="readonly", width=24).grid(
                row=5, column=1, sticky="w", pady=3)
            picked = set(rule.get("apps") or [])
            box = ttk.Frame(f)
            box.grid(row=6, column=1, sticky="ew", pady=3)
            av = ttk.Treeview(box, columns=("app",), show="", height=6, selectmode="browse")
            av.pack(side="left", fill="both", expand=True)
            bar = ttk.Scrollbar(box, orient="vertical", command=av.yview)
            bar.pack(side="right", fill="y")
            av.configure(yscrollcommand=bar.set)

            def mark(it):
                return ("\u2611 " if it["id"] in picked else "\u2610 ") + it["name"]
            choices = pickable + [self.exe_item(x[4:]) for x in rule.get("apps") or [] if x.startswith("exe:")]
            for i, it in enumerate(choices):
                av.insert("", "end", iid=str(i), values=(mark(it),))

            def toggle(row):
                if row:
                    it = choices[int(row)]
                    picked.symmetric_difference_update({it["id"]})
                    av.item(row, values=(mark(it),))
            av.bind("<ButtonRelease-1>", lambda e: toggle(av.identify_row(e.y)))
            av.bind("<space>", lambda e: toggle(av.focus()))

            picked_acc = set(rule.get("accounts") or [])      # RA1
            abox = ttk.Frame(f)
            abox.grid(row=6, column=1, sticky="ew", pady=3)
            cv = ttk.Treeview(abox, columns=("acc",), show="", height=6, selectmode="browse")
            cv.pack(side="left", fill="both", expand=True)
            cbar = ttk.Scrollbar(abox, orient="vertical", command=cv.yview)
            cbar.pack(side="right", fill="y")
            cv.configure(yscrollcommand=cbar.set)

            def amark(a):
                return ("\u2611 " if a["id"] in picked_acc else "\u2610 ") + acc_names[a["id"]]
            for i, acc in enumerate(accounts):
                cv.insert("", "end", iid=str(i), values=(amark(acc),))

            def atoggle(row):
                if row:
                    acc = accounts[int(row)]
                    picked_acc.symmetric_difference_update({acc["id"]})
                    cv.item(row, values=(amark(acc),))
            cv.bind("<ButtonRelease-1>", lambda e: atoggle(cv.identify_row(e.y)))
            cv.bind("<space>", lambda e: atoggle(cv.focus()))

            def show_apps(*_a):
                for frame, scope in ((box, "apps"), (abox, "account")):
                    if by_label.get(vs.get()) == scope:
                        frame.grid()
                    else:
                        frame.grid_remove()
            vs.trace_add("write", show_apps)
            show_apps()
            vt.trace_add("write", lambda *a: hl.config(text=rule_help(vt.get())))
            hl.config(text=rule_help(vt.get()))
            res = {}

            def ok():
                cand = {"type": vt.get(), "value": tx.get("1.0", "end").strip(), "action": va.get(), "note": vn.get(),
                        "scope": by_label.get(vs.get(), "tunneled"),
                        "apps": [it["id"] for it in choices if it["id"] in picked],
                        "accounts": [a["id"] for a in accounts if a["id"] in picked_acc]}
                c, e = validate_rule(cand, {s["tag"] for s in work["rule_sets"]})
                if e:
                    messagebox.showerror("Routing rule", e, parent=sub)
                    return
                if c.get("scope") == "apps":
                    if not c["apps"]:
                        messagebox.showerror("Routing rule", fa_text("Select at least one program."), parent=sub)
                        return
                    others = shared_exe(c["apps"])
                    if others and not messagebox.askyesno("Routing rule", fa_text(
                            "These items share the same exe, so the rule also affects them: {0}\nContinue?").format(
                            fa_text(", ").join(others)), parent=sub):
                        return
                if c.get("scope") == "account" and not c["accounts"]:
                    messagebox.showerror("Routing rule", fa_text("Select at least one account."), parent=sub)
                    return
                res["v"] = c
                sub.destroy()
            bf = ttk.Frame(f)
            bf.grid(row=7, column=0, columnspan=2, sticky="e", pady=(10, 0))
            ttk.Button(bf, text="Cancel", command=sub.destroy).pack(side="right", padx=(6, 0))
            ttk.Button(bf, text="OK", command=ok).pack(side="right")
            sub.bind("<Escape>", lambda e: sub.destroy())
            sub.bind("<Control-Return>", lambda e: ok())
            self._center(sub, 560)
            self._modal(sub, tx)
            sub.wait_window()
            return res.get("v")

        def rule_add():
            r = ask_rule({})
            if r:
                work["rules"].append(r)
                refresh_rules([len(work["rules"]) - 1])

        def rule_edit(e=None):
            idx = sel(rt)
            if not idx:
                return
            r = ask_rule(work["rules"][idx[0]])
            if r:
                work["rules"][idx[0]] = r
                refresh_rules([idx[0]])

        def rule_delete(e=None):
            idx = sel(rt)
            for i in reversed(idx):
                del work["rules"][i]
            refresh_rules()

        def rule_move(delta):
            idx = sel(rt)
            rules = work["rules"]
            if not idx or (delta < 0 and idx[0] == 0) or (delta > 0 and idx[-1] == len(rules) - 1):
                return
            for i in (idx if delta < 0 else idx[::-1]):
                rules[i], rules[i + delta] = rules[i + delta], rules[i]
            refresh_rules([i + delta for i in idx])

        def export_rules(kind):
            gather()
            text = routing_to_json(work)
            if kind == "file":
                path = filedialog.asksaveasfilename(parent=dlg, defaultextension=".json", initialfile="routing.json",
                                                    filetypes=[("JSON", "*.json"), ("All", "*.*")])
                if not path:
                    return
                try:
                    with open(path, "w", encoding="utf-8") as f:
                        f.write(text + "\n")
                except OSError as e:
                    messagebox.showerror("Export", str(e), parent=dlg)
            else:
                self.clipboard_clear()
                self.clipboard_append(text)

        def import_rules(kind):
            if kind == "file":
                path = filedialog.askopenfilename(parent=dlg, filetypes=[("JSON", "*.json"), ("All", "*.*")])
                if not path:
                    return
                try:
                    with open(path, encoding="utf-8-sig") as f:
                        text = f.read(2000000)
                except OSError as e:
                    messagebox.showerror("Import", str(e), parent=dlg)
                    return
            else:
                try:
                    text = dlg.clipboard_get()
                except tk.TclError:
                    messagebox.showerror("Import", fa_text('The clipboard is empty.'), parent=dlg)
                    return
            try:
                raw = routing_from_json(text)
            except ValueError as e:
                messagebox.showerror("Import", str(e), parent=dlg)
                return
            mode = messagebox.askyesnocancel("Import", fa_text('Yes = replace all rules and rule-sets (and DNS settings if in the file)\nNo = add to the current ones\nCancel = abort'), parent=dlg)
            if mode is None:
                return
            gather()
            cand = dict(work)
            if mode:
                cand.update({k: raw[k] for k in ROUTING_EXPORT_KEYS if k in raw})
                cand["rules"] = list(raw.get("rules") or [])
                cand["rule_sets"] = list(raw.get("rule_sets") or [])
            else:
                have = {s.get("tag") for s in work["rule_sets"]}
                cand["rule_sets"] = work["rule_sets"] + [s for s in (raw.get("rule_sets") or [])
                                                         if isinstance(s, dict) and s.get("tag") not in have]
                cand["rules"] = work["rules"] + list(raw.get("rules") or [])
            clean, errs = validate_routing(cand)
            work.update(clean)
            load_dns()
            refresh_rules()
            refresh_sets()
            if errs:
                messagebox.showwarning("Import", fa_text('Some items were rejected:\n') + "\n".join(errs[:12]), parent=dlg)

        bar = ttk.Frame(rp)
        bar.pack(fill="x", pady=(2, 0))
        for text, cmd in (("Add", rule_add), ("Edit", rule_edit), ("Delete", rule_delete),
                          ("Up", lambda: rule_move(-1)), ("Down", lambda: rule_move(1))):
            ttk.Button(bar, text=text, command=cmd, width=8).pack(side="left", padx=(0, 4))
        for title, fn in (("Import", import_rules), ("Export", export_rules)):
            mb = ttk.Menubutton(bar, text=title)
            m = tk.Menu(mb, tearoff=0)
            m.add_command(label="file...", command=lambda f=fn: f("file"))
            m.add_command(label="clipboard", command=lambda f=fn: f("clip"))
            mb["menu"] = m
            mb.pack(side="left", padx=(8 if title == "Import" else 0, 4))

        ready = self.READY_RULES        # لیست در 374 (منوی راست‌کلیک و پنجره‌ی ویرایش هم از آن استفاده می‌کنند)

        def add_ready(rule):
            c, e = validate_rule(rule)
            if e:
                messagebox.showerror("Routing rule", e, parent=dlg)
                return
            c["note"] = fa_text(c.get("note", ""))[:80]
            if not any(self._rule_key(r) == self._rule_key(c) for r in work["rules"]):
                at = 0 if c["action"] == "block" else len(work["rules"])     # بستن‌ها بالاتر از قانون‌های تونل
                work["rules"].insert(at, c)
                refresh_rules([at])
        mb = ttk.Menubutton(bar, text="Ready rules")
        rm = tk.Menu(mb, tearoff=0)
        for title, rule in ready:
            rm.add_command(label=title, command=lambda r=rule: add_ready(r))
        mb["menu"] = rm
        mb.pack(side="left", padx=(8, 4))
        rt.bind("<Double-1>", rule_edit)
        rt.bind("<Delete>", rule_delete)

        # ---- تب Rule sets ----
        sp = ttk.Frame(nb, padding=8)
        nb.add(sp, text=" Rule sets ")
        ttk.Label(sp, foreground=grey, wraplength=640, justify="left",
                  text=fa_text('rule-set = an online list of domains/IPs (like geosite/geoip). The sing-box core downloads it from the https address (when the tunnel starts and every 7 days); nothing is downloaded without your approval. After defining it, put the tag in the Rules tab with type rule_set.')).pack(anchor="w")
        sv = table(sp, (("tag", "Tag", 160), ("format", "Format", 70), ("url", "URL", 440)))

        def refresh_sets(select=()):
            sv.delete(*sv.get_children())
            for i, s in enumerate(work["rule_sets"]):
                sv.insert("", "end", iid=str(i), values=(s["tag"], s["format"], s["url"]))
            for i in select:
                if sv.exists(str(i)):
                    sv.selection_add(str(i))

        def ask_set(rs):
            sub = tk.Toplevel(dlg)
            sub.title("Rule set")
            sub.transient(dlg)
            f = ttk.Frame(sub, padding=12)
            f.pack(fill="both", expand=True)
            f.columnconfigure(1, weight=1)
            vs = {k: tk.StringVar(value=str(rs.get(k, d))) for k, d in (("tag", ""), ("url", "https://"), ("format", "binary"))}
            ttk.Label(f, text="Tag").grid(row=0, column=0, sticky="w", pady=3, padx=(0, 10))
            EditEntry(f, vs["tag"], width=30).grid(row=0, column=1, sticky="w", pady=3)
            ttk.Label(f, text="URL (https://)").grid(row=1, column=0, sticky="w", pady=3, padx=(0, 10))
            EditEntry(f, vs["url"], width=60).grid(row=1, column=1, sticky="ew", pady=3)
            ttk.Label(f, text="Format").grid(row=2, column=0, sticky="w", pady=3, padx=(0, 10))
            ttk.Combobox(f, textvariable=vs["format"], values=list(RULE_SET_FORMATS), state="readonly", width=10).grid(
                row=2, column=1, sticky="w", pady=3)
            ttk.Label(f, foreground=grey, wraplength=460, justify="left",
                      text=fa_text('binary = .srs file; source = .json file (sing-box source rule-set format).')).grid(
                row=3, column=0, columnspan=2, sticky="w")
            res = {}

            def ok():
                c, e = validate_rule_set({k: v.get() for k, v in vs.items()})
                if e:
                    messagebox.showerror("Rule set", e, parent=sub)
                    return
                res["v"] = c
                sub.destroy()
            bf = ttk.Frame(f)
            bf.grid(row=4, column=0, columnspan=2, sticky="e", pady=(10, 0))
            ttk.Button(bf, text="Cancel", command=sub.destroy).pack(side="right", padx=(6, 0))
            ttk.Button(bf, text="OK", command=ok).pack(side="right")
            sub.bind("<Escape>", lambda e: sub.destroy())
            sub.bind("<Return>", lambda e: ok())
            self._center(sub, 620)
            self._modal(sub)
            sub.wait_window()
            return res.get("v")

        def set_add():
            s = ask_set({})
            if not s:
                return
            if any(x["tag"] == s["tag"] for x in work["rule_sets"]):
                messagebox.showerror("Rule set", fa_text('tag "{0}" already exists.').format(s['tag']), parent=dlg)
                return
            work["rule_sets"].append(s)
            refresh_sets([len(work["rule_sets"]) - 1])

        def set_edit(e=None):
            idx = sel(sv)
            if not idx:
                return
            old = work["rule_sets"][idx[0]]
            s = ask_set(old)
            if not s:
                return
            if s["tag"] != old["tag"] and any(x["tag"] == s["tag"] for x in work["rule_sets"]):
                messagebox.showerror("Rule set", fa_text('tag "{0}" already exists.').format(s['tag']), parent=dlg)
                return
            if s["tag"] != old["tag"]:                                      # ارجاعات توی قانون‌ها هم عوض بشه
                for r in work["rules"]:
                    if r.get("type") == "rule_set":
                        r["value"] = ", ".join(s["tag"] if v == old["tag"] else v for v in split_rule_values(r.get("value")))
                refresh_rules()
            work["rule_sets"][idx[0]] = s
            refresh_sets([idx[0]])

        def set_delete(e=None):
            idx = sel(sv)
            if not idx:
                return
            tags = {work["rule_sets"][i]["tag"] for i in idx}
            used = [r for r in work["rules"] if r.get("type") == "rule_set" and tags & set(split_rule_values(r.get("value")))]
            if used and not messagebox.askyesno("Rule set", fa_text('{0} rules use this rule-set and will be removed too. Continue?').format(len(used)),
                                                parent=dlg):
                return
            for r in used:
                if r in work["rules"]:
                    work["rules"].remove(r)
            for i in reversed(idx):
                del work["rule_sets"][i]
            refresh_sets()
            refresh_rules()

        def add_preset(name):
            p = RULE_SET_PRESETS[name]
            if not messagebox.askyesno("Preset: " + name,
                                       fa_text('This preset adds two official rule-sets from the SagerNet repository (') + ", ".join(s["tag"] for s in p["rule_sets"]) +
                                       fa_text(') and two direct rules for them.\n\nThe sing-box core downloads them directly from GitHub when the tunnel starts and every 7 days. Continue?'),
                                       parent=dlg):
                return
            have = {s["tag"] for s in work["rule_sets"]}
            for s in p["rule_sets"]:
                if s["tag"] not in have:
                    work["rule_sets"].append(dict(s))
            seen = {(r.get("type"), r.get("value"), r.get("action")) for r in work["rules"]}
            for r in p["rules"]:
                if (r["type"], r["value"], r["action"]) not in seen:
                    work["rules"].append(dict(r))
            refresh_sets()
            refresh_rules()

        bar = ttk.Frame(sp)
        bar.pack(fill="x", pady=(2, 0))
        for text, cmd in (("Add", set_add), ("Edit", set_edit), ("Delete", set_delete)):
            ttk.Button(bar, text=text, command=cmd, width=8).pack(side="left", padx=(0, 4))
        mb = ttk.Menubutton(bar, text="Add preset")
        pm = tk.Menu(mb, tearoff=0)
        for name in RULE_SET_PRESETS:
            pm.add_command(label=name + "...", command=lambda n=name: add_preset(n))
        mb["menu"] = pm
        mb.pack(side="left", padx=(8, 4))
        sv.bind("<Double-1>", set_edit)
        sv.bind("<Delete>", set_delete)
        refresh_rules()
        refresh_sets()

        # ---- دکمه‌های پایین ----
        def ok():
            gather()
            clean, errs = validate_routing(work)
            if errs:
                messagebox.showerror("Routing & DNS", "\n".join(errs[:12]), parent=dlg)
                return
            with self.tstore.lock:
                self.tstore.data["routing"] = clean
            self.tstore.save()
            dlg.destroy()
            self.routing_apply()
        bf = ttk.Frame(dlg)
        bf.pack(fill="x", padx=10, pady=10)
        ttk.Button(bf, text="Cancel", command=dlg.destroy).pack(side="right", padx=(6, 0))
        ttk.Button(bf, text="OK", command=ok).pack(side="right")
        dlg.bind("<Escape>", lambda e: dlg.destroy())
        self._center(dlg, 700)
        self._modal(dlg)

    def acc_duplicate(self):
        sel = self.acc_selected()
        with self.tstore.lock:
            for a in sel:
                b = json.loads(json.dumps(a))
                b.update(id=uuid.uuid4().hex[:12], name=a["name"] + " (copy)", sub_id="")
                for k in ("delay_ms", "last_test", "speed_down", "speed_up", "exit_ip", "country", "isp", "dns_info", "test_kind"):
                    b.pop(k, None)
                self.tstore.accounts.append(normalize_account(b))
        if sel:
            self.acc_done(f"Duplicated {len(sel)}")

    def acc_delete(self):
        ids = [a["id"] for a in self.acc_selected()]
        if not ids:
            return "break"
        used = [it["name"] for it in self.items if it.get("tunnel") in ids]
        msg = fa_text('Delete {0} accounts?').format(len(ids))
        if used:
            msg += fa_text('\nThese programs use them: ') + fa_text(', ').join(used[:8])
        if messagebox.askyesno("Delete", msg, parent=self):
            self.acc_done(f"Deleted {self.tstore.remove_accounts(ids)}")
        return "break"

    def acc_move(self, delta):
        ids = [a["id"] for a in self.acc_selected()]
        if ids:
            self.settings["acc_sort"] = ["", False]       # جابه‌جایی دستی = ترتیب دستی
            self.save_soon()
            picked = set(ids)
            with self.tstore.lock:                        # بالا/پایین داخل همان اشتراک (یا «اکانت‌های دیگر»)
                lst = self.tstore.accounts
                subs = {s["id"] for s in self.tstore.data["subs"]}
                groups = {}
                for n, a in enumerate(lst):
                    groups.setdefault(a.get("sub_id") if a.get("sub_id") in subs else "", []).append(n)
                for slots in groups.values():
                    part = [lst[n] for n in slots]
                    if abs(delta) > 1:                    # RQ9: به اول/آخر همان گروه
                        part.sort(key=lambda a: (a["id"] in picked) == (delta > 0))
                    else:
                        for i in (range(len(part)) if delta < 0 else range(len(part) - 1, -1, -1)):
                            j = i + delta
                            if part[i]["id"] in picked and 0 <= j < len(part) and part[j]["id"] not in picked:
                                part[i], part[j] = part[j], part[i]
                    for n, a in zip(slots, part):
                        lst[n] = a
            self.acc_done("Moved")

    def acc_links(self, accts):
        links = []
        for a in accts:
            try:
                links.append(account_to_link(a))
            except Exception as e:
                self.log(f"export failed for {a['name']!r}: {type(e).__name__}")
        return links

    def acc_share(self):                                    # SZ4: همه‌ی خروجی‌ها در یک پنجره
        for en, fa in (("Share...", "اشتراک‌گذاری..."), ("Share accounts", "اشتراک‌گذاری اکانت"),
                       ("Selected accounts ({0})", "اکانت‌های انتخاب‌شده ({0})"), ("All accounts ({0})", "همه‌ی اکانت‌ها ({0})"),
                       ("Copy links", "کپی لینک‌ها"), ("Encode as Base64", "کدگذاری Base64"),
                       ("Save text file...", "ذخیره‌ی فایل متنی..."), ("Send file (.arshare)...", "فایل ارسال (.arshare)...")):
            FA_UI.setdefault(en, fa)
        picked = len(self.acc_selected())
        total = len(self.acc_selected(True))                # همان چیزی که خروجی گرفته می‌شود (نمای فعلی)
        dlg = tk.Toplevel(self)
        dlg.title("Share accounts")
        dlg.transient(self)
        frm = ttk.Frame(dlg, padding=12)
        frm.pack(fill="both", expand=True)
        everything = tk.BooleanVar(value=not picked)
        b64 = tk.BooleanVar(value=False)
        one = ttk.Radiobutton(frm, text=fa_text("Selected accounts ({0})").format(picked), variable=everything, value=False)
        one.pack(anchor="w")
        if not picked:
            one.state(["disabled"])
        ttk.Radiobutton(frm, text=fa_text("All accounts ({0})").format(total), variable=everything, value=True).pack(anchor="w")
        ttk.Checkbutton(frm, text="Encode as Base64", variable=b64).pack(anchor="w", pady=(8, 0))

        def run(kind):
            every = everything.get()
            if kind == "text" and b64.get():
                kind = "b64"
            dlg.destroy()
            if every:                                       # «همه» = همه‌ی نمای فعلی (مثل Export قبلی)
                self.acc_export(True, kind)
            else:
                self.acc_export(False, kind)

        def send():
            dlg.destroy()
            self.share_dialog()
        bf = ttk.Frame(frm)
        bf.pack(fill="x", pady=(12, 0))
        for text, cmd in (("Copy links", lambda: run("text")), ("Save text file...", lambda: run("file")),
                          ("Send file (.arshare)...", send)):
            ttk.Button(bf, text=text, command=cmd).pack(side="left", padx=(0, 6))
        dlg.bind("<Escape>", lambda e: dlg.destroy())
        self._center(dlg)
        self._modal(dlg)
        return "break"

    def acc_copy(self):
        self.acc_export(False, "text")
        return "break"

    def acc_export(self, everything, kind):
        accts = self.acc_selected(everything)
        links = self.acc_links(accts)
        if not links:
            self.tun_status.config(text=fa_text('Nothing to export'))
            return
        text = "\n".join(links)
        if kind == "file":
            path = filedialog.asksaveasfilename(parent=self, defaultextension=".txt")
            if not path:
                return
            try:
                with open(path, "w", encoding="utf-8") as f:
                    f.write(text + "\n")
            except OSError as e:
                messagebox.showerror("Export", str(e), parent=self)
                return
        else:
            self.clipboard_clear()
            self.clipboard_append(base64.b64encode(text.encode()).decode() if kind == "b64" else text)
        self.tun_status.config(text=f"Exported {len(links)} / {len(accts)}")

    def acc_imported(self, call):
        """call() یکی از tunnel_import_* رو اجرا می‌کنه."""
        try:
            res = call()
        except Exception as e:
            messagebox.showerror("Import", mask_secret(str(e)), parent=self)
            return
        self.acc_done(fa_text('Import: +{0}, duplicates {1}, errors {2}').format(res[0], res[1], len(res[-1])), save=False)

    def acc_from_file(self):
        path = filedialog.askopenfilename(parent=self)
        if path and self.share_sniff(path):
            self.share_import(path)
        elif path and psiphon_config_file(path):      # کانفیگ سایفون = اشتراک کشورها
            self.psiphon_add(path)
        elif path and (path.lower().endswith(".db") or os.path.basename(path).lower() == "guinconfig.json"):      # SZ2: v2rayN
            self.acc_imported(lambda: self.tunnel_import_v2rayn(path))
        elif path:
            self.acc_imported(lambda: self.tunnel_import_file(path))

    def acc_from_v2rayn(self):
        path = filedialog.askopenfilename(parent=self, filetypes=[("v2rayN", "*.db *.json"), ("All", "*.*")])
        if path:
            self.acc_imported(lambda: self.tunnel_import_v2rayn(path))

    def acc_paste_dialog(self):                     # SZ2: «وارد کردن» = متن/کلیپ‌بورد یا فایل
        FA_UI.setdefault("Import accounts", "وارد کردن اکانت")
        FA_UI.setdefault("From file...", "از فایل...")
        dlg = tk.Toplevel(self)
        dlg.title("Import accounts")
        dlg.transient(self)
        txt = tk.Text(dlg, width=80, height=12, wrap="none")
        txt.pack(fill="both", expand=True, padx=8, pady=8)
        try:
            clip = self.clipboard_get()
        except tk.TclError:
            clip = ""
        if clip and (is_wireguard_conf(clip) or split_sub_links(clip)[0] or parse_text_blob(clip)[0]):
            txt.insert("1.0", clip)              # فقط وقتی کلیپ‌بورد واقعا اکانت/اشتراک دارد

        def wireguard(data):
            added, skipped, replaced = self.tstore.add_accounts([parse_wireguard_conf(data, "WireGuard")], "skip")
            self.tstore.save()
            return added, skipped, replaced, []

        def ok():
            data = txt.get("1.0", "end")
            dlg.destroy()
            call = wireguard if is_wireguard_conf(data) else self.tunnel_import_text
            self.acc_imported(lambda: call(data))

        def from_file():
            dlg.destroy()
            self.acc_from_file()
        bf = ttk.Frame(dlg)
        bf.pack(fill="x", padx=8, pady=(0, 8))
        ttk.Button(bf, text="From file...", command=from_file).pack(side="left")
        ttk.Button(bf, text="Import", command=ok).pack(side="right")
        dlg.bind("<Escape>", lambda e: dlg.destroy())
        self._center(dlg)
        txt.focus_set()

