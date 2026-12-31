    # ---------- AG2: جدول اکانت‌ها درختی، مثل تب Traffic (ستون نام = #0 با + / − خود Treeview) ----------
    DEFAULT_SETTINGS.setdefault("acc_namefix", False)    # یک‌بار پاک‌کردن عرض خیلی پهن ذخیره‌شده‌ی Name
    ACC_CHAIN_GROUP = "g:chain"                 # دسته‌ی زنجیره‌ها (id اشتراک‌ها hex است و با این قاطی نمی‌شود)
    for _en, _fa in (("Chains", "زنجیره‌ها"), ("New chain", "زنجیره‌ی جدید"), ("Error", "خطا")):
        FA_UI.setdefault(_en, _fa)

    @staticmethod
    def acc_group_rows(ids, owner, sub_order, keep=()):
        """-> (ترتیب ردیف‌ها, {سرگروه: اکانت‌ها}). ids بیرون از owner = زنجیره‌ها (دسته‌ی اول).
        فرزندهای گروه بسته هم می‌آیند؛ باز/بسته بودن را خود Treeview نشان می‌دهد."""
        known, found, chains = set(sub_order), {}, []
        for i in ids:
            if i in owner:
                found.setdefault(owner[i] if owner[i] in known else "", []).append(i)
            else:
                chains.append(i)
        lines, members = [], {}
        if chains:
            members["g:chain"] = chains
            lines += ["g:chain"] + chains
        for key in list(sub_order) + [""]:
            if key in found or key in keep:          # SZ11: اشتراک خالی/ذخیره/خطادار هم سرگروه دارد
                members["g:" + key] = found.get(key, [])
                lines += ["g:" + key] + found.get(key, [])
        return lines, members

    def acc_tree_show(self, rows, owner, sub_order, sub_info, sub_health, subs, names, filtering, keep):
        """rows = [(iid, {ستون: مقدار}, تگ)] بعد از فیلتر و مرتب‌سازی."""
        lines, members = self.acc_group_rows([i for i, _r, _t in rows], owner, sub_order, keep)
        self._acc_members = members
        self._acc_view = [i for mine in members.values() for i in mine]
        cols = [c[0] for c in self.ACC_COLS]
        by_id = {i: r for i, r, _t in rows}
        cells = {i: (" " + str(r["name"]), [r.get(c, "") for c in cols], (tag,) if tag else ()) for i, r, tag in rows}
        parent = {i: head for head, mine in members.items() for i in mine}
        closed = set(self.settings.get("acc_closed") or [])
        opened, self._acc_head_text = {}, {}
        for head, mine in members.items():
            key = head[2:]
            opened[head] = filtering or key not in closed          # جستجو/فیلتر = همه باز
            ok = sum(1 for i in mine if by_id[i].get("delay") not in ("", None))
            row = dict.fromkeys(cols, "")
            row["status"] = f"OK {ok}"
            if head == self.ACC_CHAIN_GROUP:
                title = fa_text("Chains")
                self._acc_head_text[head] = f"{title} ({len(mine)}) · OK {ok}"
            else:
                title = subs.get(key) or fa_text("Other accounts")
                info = sub_info.get(key)
                count, good, tested = sub_health.get(key, (len(mine), 0, False)) if info else (len(mine), ok, True)
                if info and info.get("reserve"):
                    count += len(info.get("held") or [])
                via = str((info or {}).get("via") or "")
                via = (names.get(via[8:]) or "(missing)") if via.startswith("account:") else via
                via = "" if via == "direct" else fa_text("Default account") if via == "core" else via
                busy = key in getattr(self, "_sub_busy", ())
                # همه‌ی مشخصات اشتراک (لینک، مصرف، انقضا، خطا): پایین تب، وقتی سرگروه انتخاب است
                self._acc_head_text[head] = self.acc_head_text("", title, count, good if tested else "-", info, via, busy).lstrip()
                if busy:
                    row["status"] = fa_text("Updating...")
                elif info and info.get("last_error"):
                    row["status"] = "\u26a0 " + fa_text("Error")
            row["name"] = title                       # تعداد در ستون وضعیت و خط پایین هست
            cells[head] = (" " + row["name"], [row[c] for c in cols], ("grp",))
        for head in list(members):                          # SZ11: حساب‌های «ذخیره برای بعد»
            info = sub_info.get(head[2:]) or {}
            if not info.get("reserve"):
                continue
            at = lines.index(head) + 1
            for a in info.get("held") or []:
                iid = f"h:{head[2:]}:{a['id']}"
                row = dict.fromkeys(cols, "")
                row["name"] = str(a.get("name") or a.get("address"))
                row["address"] = a.get("address") or ""
                cells[iid] = (" " + row["name"], [row[c] for c in cols], ("held",))
                parent[iid] = head
                lines.insert(at, iid)
                at += 1
        self.acc_tree_fill(lines, parent, cells, opened)

    def acc_tree_fill(self, lines, parent, cells, opened):
        tv = self.acc_tree
        order = (get_lang(), tuple(lines))
        shown = self._acc_shown
        if shown.get("") == order and all(tv.exists(i) for i in lines):     # همان ردیف‌ها: فقط تغییرکرده‌ها (با هزاران اکانت سریع)
            for iid in lines:
                if shown.get(iid) != cells[iid]:
                    text, values, tags = cells[iid]
                    tv.item(iid, text=text, values=values, tags=tags)
        else:
            sel, cur = set(tv.selection()), tv.focus()
            tv.delete(*tv.get_children())
            for iid in lines:                       # سرگروه همیشه پیش از فرزندهایش است
                text, values, tags = cells[iid]
                tv.insert(parent.get(iid, ""), "end", iid=iid, text=text, values=values, tags=tags)
            tv.selection_set([i for i in lines if i in sel])
            if cur and tv.exists(cur):
                tv.focus(cur)
        for head, on in opened.items():
            tv.item(head, open=on)
        cells[""] = order
        self._acc_shown = cells

    def acc_visible(self):
        """ردیف‌های دیده‌شده به ترتیب (فرزند گروه‌های باز هم)."""
        return visible_rows(self.acc_tree)

    def acc_group_info(self, _e=None):
        head = self.acc_header_focus()
        if head and not self._test_busy:
            self.tun_status.config(text=self._acc_head_text.get(head, ""))

    def acc_sign_hit(self, e, row):
        """کلیک روی + / − سرگروه."""
        return "indicator" in str(self.acc_tree.identify_element(e.x, e.y)).lower()

    def acc_hide_selected(self, head):
        kids = self.acc_tree.get_children(head)
        if kids:                                    # ردیف پنهان انتخاب نماند (Delete/تست ناخواسته)
            self.acc_tree.selection_remove(*kids)

    def acc_toggle(self, row, want=None):
        if row not in self._acc_members:
            return None
        key, closed = row[2:], set(self.settings.get("acc_closed") or [])
        if (key in closed) if want is None else want:
            closed.discard(key)
        else:
            closed.add(key)
            self.acc_hide_selected(row)
        self.settings["acc_closed"] = sorted(closed)
        self.save_soon()
        self.acc_refresh()
        if self.acc_tree.exists(row):
            self.acc_tree.focus(row)
        return "break"

    def acc_toggle_all(self):
        keys = {h[2:] for h in self._acc_members}
        closed = set(self.settings.get("acc_closed") or [])
        if not keys & closed:
            for head in self._acc_members:
                self.acc_hide_selected(head)
        self.settings["acc_closed"] = sorted(closed - keys if keys & closed else closed | keys)
        self.save_soon()
        self.acc_refresh()
