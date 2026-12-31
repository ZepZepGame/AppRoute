    # ---------- table ----------
    def refresh_tree(self, select=None):
        sel = [select] if select else list(self.tree.selection())     # انتخاب چندتایی بماند
        cur = select or self.tree.focus()
        self.tree.delete(*self.tree.get_children())
        for it in self.items:                                 # ردیف‌های مخفی (فیلتر/گروه) هم پاک شوند
            if self.tree.exists(it["id"]):
                self.tree.delete(it["id"])
        self._row_img.clear()
        for it in self.items:
            self.tree.insert("", "end", iid=it["id"], tags=("idle",),
                             values=(it["name"], "", "", "", "", "", it["target"], it["start_in"], it.get("notes", "")))
        picked = self.get(select) if select else None
        if picked and self.settings.get("group_apps"):        # آیتم تازه/انتخاب‌شده داخل گروه بسته نماند
            self.__dict__.setdefault("_groups_open", set()).add(self.group_key(picked))
        self.apply_tag_filter()
        sel = [i for i in sel if self.tree.exists(i)]
        if sel:
            cur = cur if cur in sel else sel[0]
            self.tree.selection_set(sel)
            self.tree.focus(cur)
            self.tree.see(cur)
        self.update_rows()
        self.empty_hint_update()                              # Y9

    # ---------- 9C.4: فیلتر تگ (مخفی‌کردن با detach؛ self.items دست نمی‌خورد) ----------
    def item_visible(self, it):
        """M6.1: فیلتر تگ + جستجوی زنده‌ی نوار Mini (هر دو با detach همان جدول کار می‌کنند)."""
        tag = getattr(self, "tag_filter", "")
        if tag and not item_has_tag(it, tag):
            return False
        q = getattr(self, "search_q", "")
        if q:
            hay = " ".join(str(it.get(k) or "") for k in ("name", "target", "start_in", "notes"))
            hay += " " + " ".join(it.get("tags", []))
            if q not in hay.casefold():
                return False
        return True

    def apply_tag_filter(self):
        keep = [i["id"] for i in self.items if self.item_visible(i)]
        keep, self._group_info = self.group_layout(keep)
        keep_set = set(keep)
        hidden = [i["id"] for i in self.items if i["id"] not in keep_set and self.tree.exists(i["id"])]
        if hidden:
            self.tree.selection_remove(*hidden)               # Delete/Kill روی ردیف نادیده اثر نکند
            self.tree.detach(*hidden)
        for iid in keep:
            if self.tree.exists(iid):
                self.tree.reattach(iid, "", "end")
        self.group_names()
        return len(keep)

    # ---------- NW2: شورتکات‌های یک برنامه در یک ردیف (پیش‌فرض خاموش) ----------
    FA_UI.setdefault("Group the same program in one row", "شورتکات‌های یک برنامه در یک ردیف")

    def group_key(self, it):
        try:
            path = exe_from_target(os.path.expandvars(str(it.get("target") or "")))
        except Exception:
            return ""
        name = str(path or "").replace("/", "\\").rsplit("\\", 1)[-1].lower()
        return name if name.endswith(".exe") else ""

    def group_layout(self, keep):
        """-> (ردیف‌های دیده‌شده به ترتیب، {id: (نقش، تعداد مخفی)}). هنگام فیلتر/جستجو گروه‌بندی نمی‌شود.
        گروه بسته: ردیف اول + عضوهای در حال اجرا."""
        if not self.settings.get("group_apps") or getattr(self, "tag_filter", "") or getattr(self, "search_q", ""):
            return keep, {}
        members = {}
        for it in self.items:
            key = self.group_key(it)
            if key:
                members.setdefault(key, []).append(it["id"])
        by_id = {i: k for k, ids in members.items() if len(ids) > 1 for i in ids}
        opened = self.__dict__.setdefault("_groups_open", set())
        out, info, done = [], {}, set()
        for iid in keep:
            key = by_id.get(iid)
            if not key:
                out.append(iid)
            elif key not in done:
                done.add(key)
                lead, rest = members[key][0], members[key][1:]
                shown = rest if key in opened else [i for i in rest if self.states.get(i) == "running"]
                info[lead] = ("open" if key in opened else "closed", len(rest) - len(shown))
                info.update((i, ("member", 0)) for i in shown)
                out += [lead] + shown
        return out, info

    def group_label(self, it):
        role, n = getattr(self, "_group_info", {}).get(it["id"], ("", 0))
        if role == "closed":
            return f"▸ {it['name']}" + (f"  (+{n})" if n else "")
        if role == "open":
            return f"▾ {it['name']}"
        return f"    {it['name']}" if role == "member" else it["name"]

    def group_names(self):
        for it in self.items:
            if self.tree.exists(it["id"]):
                self.tree.set(it["id"], "name", self.group_label(it))

    def group_is_lead(self, iid):
        return getattr(self, "_group_info", {}).get(iid, ("", 0))[0] in ("open", "closed")

    def group_marker_hit(self, e, iid):
        """کلیک روی نشان ▸/▾ اول ستون نام."""
        if not self.group_is_lead(iid) or self.col_name_at(e.x) != "name":
            return False
        bb = self.tree.bbox(iid, "name")
        return bool(bb) and e.x - bb[0] < 24

    def group_toggle(self, iid):
        it = self.get(iid)
        if not it or not self.group_is_lead(iid):
            return
        self.close_editor(True)
        self.__dict__.setdefault("_groups_open", set()).symmetric_difference_update({self.group_key(it)})
        self.apply_tag_filter()
        self.grid_view.request()

    def set_grouping(self, on):
        self.settings["group_apps"] = bool(on)
        self.close_editor(True)
        self.apply_tag_filter()
        self.grid_view.request()
        self.save_soon()

    def set_tag_filter(self, tag):
        self.tag_filter = (tag or "").strip().casefold()
        self.v_tag.set(self.tag_filter)
        n = self.apply_tag_filter()
        self.update_rows()
        self.empty_hint_update()                              # Y9
        self.grid_view.request()
        self.flash(f"Filter: {tag} ({n}/{len(self.items)})" if self.tag_filter else "Filter: off")

    def set_mini_search(self, q):
        """M6.1: جستجوی زنده‌ی کوچک روی نوار Mini (ترکیبی با فیلتر تگ، هر دو با detach)."""
        self.search_q = (q or "").strip().casefold()
        self.apply_tag_filter()
        self.update_rows()
        self.empty_hint_update()                              # Y9
        self.grid_view.request()
        if self.mini_active() and getattr(self, "mini_tiles", None) is not None:
            self.mini_tiles.redraw()

    def fill_tag_menu(self, menu):
        menu.delete(0, "end")
        menu.add_radiobutton(label="All (no filter)", value="", variable=self.v_tag,
                             command=lambda: self.set_tag_filter(""))
        seen = {}
        for it in self.items:
            for t in it.get("tags", []):
                seen.setdefault(str(t).casefold(), str(t))
        if seen:
            menu.add_separator()
        for key in sorted(seen):
            menu.add_radiobutton(label=seen[key], value=key, variable=self.v_tag,
                                 command=lambda k=key, lb=seen[key]: self.set_tag_filter(lb))
        if not seen:
            menu.add_command(label="(no tags yet - use Tags...)", state="disabled")

    def cd_sec(self, it):
        if it.get("no_cooldown"):
            return 0.0
        return float(it.get("cooldown_h") or COOLDOWN_HOURS) * 3600

    def cooldown_left(self, it):
        return max(0, it.get("cooldown_until", 0) - time.time())

    def toggle_no_cooldown(self):
        """CD1: خاموش/روشن کردن دائمی کول‌داون برای برنامه‌های انتخاب‌شده."""
        items = self.selected_items()
        if not items:
            return
        off = not all(i.get("no_cooldown") for i in items)
        for it in items:
            if off:
                it["no_cooldown"] = True
                it["cooldown_until"] = 0
            else:
                it.pop("no_cooldown", None)
        self.save()
        self.update_rows()
        self.log(f"cooldown: {'disabled' if off else 'enabled'} for {len(items)} program(s)")

    def cooldown_fraction(self, it):
        """سهم باقی‌مونده‌ی کول‌داون بین 0 و 1 (9B.5). داده‌ی قدیمی: کل = max(مدت پیش‌فرض، باقی‌مونده)."""
        left = self.cooldown_left(it)
        if left <= 0:
            return 0.0
        total = float(it.get("cooldown_total") or 0) or self.cd_sec(it)
        return min(1.0, left / max(total, left))

    def update_owned(self):
        """درخت پروسه‌ی هر آیتمی که با خود مدیر اجرا شده رو به‌روز می‌کنه (PID + زیرپروسه‌ها + محتویات Job)."""
        if not self.owned:
            return
        kids = {}
        for pid, info in self.proc_info.items():
            kids.setdefault(info[3], []).append(pid)
        now = time.time()
        for iid in list(self.owned):
            alive = {}
            for pid, c0 in self.owned[iid].items():
                info = self.proc_info.get(pid)
                if info and (c0 is None or info[2] == c0):
                    alive[pid] = info[2]
            jh = self.jobs.get(iid)
            if jh and self.jobtr:     # Job Object: نوه‌ها هم دیده می‌شن، حتی اگه لانچر بسته شده باشه
                try:
                    for pid in self.jobtr.pids(jh):
                        info = self.proc_info.get(pid)
                        if info and pid not in alive:
                            alive[pid] = info[2]
                except Exception:
                    pass
            stack = list(alive)
            while stack:
                for ch in kids.get(stack.pop(), []):
                    if ch not in alive:
                        alive[ch] = self.proc_info[ch][2]
                        stack.append(ch)
            if alive:
                self.owned[iid] = alive
            elif self.grace.get(iid, 0) <= now:
                del self.owned[iid]
                self.job_close(iid)

    def pick_by_args(self, ids, cl, by_id):
        """بین چند ردیف با exe یکسان، بهترین تطبیق آرگومان‌ها رو انتخاب می‌کنه (دقیق > شامل‌شدن)."""
        if cl is None:
            return []
        b = cmd_args(cl)
        best, out = (0, 0), []
        for i in ids:
            a = cmd_args(os.path.expandvars(by_id[i]["target"]))
            if a == b:
                sc = (2, len(a))
            elif a and a in b:
                sc = (1, len(a))
            else:
                continue
            if sc > best:
                best, out = sc, [i]
            elif sc == best:
                out.append(i)
        return out

    def rescan(self):
        """پروسس‌های در حال اجرا رو به آیتم‌ها وصل می‌کنه.
        اولویت: درخت پروسه/Job خود مدیر > تطبیق آرگومان‌ها > پروسه‌ی تازه بعد از Start > فرزندان."""
        self.proc_info = self.scanner.snapshot() if self.scanner else {}
        me = os.getpid()
        now = time.time()
        self.update_owned()
        specs = {it["id"]: match_specs(it) for it in self.items}
        by_id = {it["id"]: it for it in self.items}
        claim = {}
        for pid, (name, path, _c, _pp) in self.proc_info.items():
            if pid == me:
                continue
            for it in self.items:
                sp = specs[it["id"]]
                if sp and proc_matches(sp, name, path):
                    claim.setdefault(pid, []).append(it["id"])

        assigned = {}                                   # pid -> [ids]
        # هرچی توی درخت پروسه/Job اجراهای خود مدیره مال همون ردیفه (حتی اگه مسیرش با Target فرق داشته باشه)
        for iid, d in self.owned.items():
            for pid in d:
                if pid in self.proc_info and pid != me:
                    assigned.setdefault(pid, [iid])
        for pid, ids in claim.items():
            if pid in assigned:
                continue
            if len(ids) > 1:
                cl = self.scanner.cmdline(pid) if self.scanner else None
                ids = self.pick_by_args(ids, cl, by_id)
            if ids:
                assigned[pid] = list(ids)

        # پروسه‌ی تازه‌ای که بعد از Start پیدا شده (لانچر -> پروسه‌ی اصلی، یا آرگومان‌ها نخوند)
        for pid, ids in claim.items():
            if pid in assigned:
                continue
            created = self.proc_info[pid][2] or 0
            cands = [i for i in ids if i in self.launch
                     and now - self.launch[i][0] < LAUNCH_WINDOW
                     and pid not in self.launch[i][1]
                     and created >= self.launch[i][0] - 3]
            if cands:
                best = max(cands, key=lambda i: self.launch[i][0])
                assigned[pid] = [best]
                self.owned.setdefault(best, {})[pid] = self.proc_info[pid][2]

        # لانچر ساده‌ای که برنامه‌ی اصلی رو بیرون از Job باز کرده (مثلا Store/Explorer): هر exe تازه توی پوشه‌ی برنامه
        roots = {}
        for iid, (t0, base) in self.launch.items():
            if now - t0 < LAUNCH_WINDOW and iid in by_id:
                r = self.app_root(by_id[iid])
                if r:
                    roots[iid] = (os.path.normcase(os.path.abspath(r)) + os.sep, t0, base)
        if roots:
            for pid, info in self.proc_info.items():
                if pid in assigned or pid == me or not info[1]:
                    continue
                p, created = os.path.normcase(info[1]), info[2] or 0
                for iid, (rp, t0, base) in roots.items():
                    if p.startswith(rp) and pid not in base and created >= t0 - 3:
                        assigned[pid] = [iid]
                        self.owned.setdefault(iid, {})[pid] = info[2]
                        break

        # Z1: «بسته شد» دستی؛ PIDهایی که کاربر بسته‌شده اعلام کرده (با همان زمان ساخت) دیگر به آیتم نسبت داده نمی‌شوند
        if self._ignore:
            for iid in list(self._ignore):
                ign = self._ignore[iid]
                for pid in list(ign):
                    info = self.proc_info.get(pid)
                    if not info or (ign[pid] and info[2] != ign[pid]):
                        ign.pop(pid, None)              # پروسه مرده یا PID دوباره‌استفاده شده
                if not ign:
                    self._ignore.pop(iid, None)
            for pid, ids in list(assigned.items()):
                keep = [i for i in ids if pid not in self._ignore.get(i, ())]
                if keep:
                    assigned[pid] = keep
                else:
                    del assigned[pid]

        # فرزندان (هلپر/رندرر/آپدیتر) هر پروسه‌ی شناسایی‌شده مال همون ردیف می‌شن
        for _ in range(4):
            changed = False
            for pid, info in self.proc_info.items():
                if pid in assigned or pid == me:
                    continue
                par = assigned.get(info[3])
                if par:
                    assigned[pid] = par
                    changed = True
            if not changed:
                break

        self.pids = {it["id"]: [] for it in self.items}
        self.first_ct = {}
        for pid, ids in assigned.items():
            created = self.proc_info[pid][2]
            for i in ids:
                self.pids[i].append(pid)
                if created:
                    self.first_ct[i] = min(self.first_ct.get(i, created), created)

    def compute_state(self, it, now):
        iid = it["id"]
        proc = self.procs.get(iid)
        tracked = bool(proc and proc.poll() is None)
        if proc is not None and not tracked:
            self._last_rc[iid] = proc.poll()          # Z1: برای لاگ علت پایان
            del self.procs[iid]
        seen = bool(self.pids.get(iid)) or tracked
        live = seen or self.grace.get(iid, 0) > now
        w = self.watch.get(iid)
        if w:
            if seen and self.grace.get(iid, 0) <= now:
                self.watch.pop(iid, None)          # بعد از مهلت هنوز زنده‌ست = اجرای موفق
            elif not live:
                self.watch.pop(iid, None)
                rc = w["proc"].poll() if w.get("proc") is not None else None
                msg = (fa_text("\"{name}\": no process was detected {sec} seconds after Start").format(name=it["name"], sec=GRACE_SEC)
                       + (fa_text(" (the launched process exited with code {rc})").format(rc=rc) if rc is not None else "")
                       + fa_text(" - check the Process field or Tools > Diagnose"))
                self.log("LOST " + msg)
                self.flash(msg, 15)
        if live:
            self.miss.pop(iid, None)
            if not it["run_start"]:
                it["run_start"] = self.first_ct.get(iid) or now
                self._dirty = True
            if it["run_manual"] and seen:     # واقعا دیده شد؛ دیگه دستی نیست
                it["run_manual"] = False
                self._dirty = True
            return "running"
        if it["run_start"] and it["run_manual"]:
            return "running"
        if it["run_start"]:                   # خودش بسته شده
            n = self.miss.get(iid, 0) + 1
            if n < 3:                         # دو تیک تحمل: ریستارت کوتاه برنامه / خطای لحظه‌ای اسکن
                self.miss[iid] = n
                return "running"
            self.miss.pop(iid, None)
            it["run_start"] = 0
            self._dirty = True
            rc = self._last_rc.pop(iid, None)
            self._ignore.pop(iid, None)
            self.log(f"CLOSED {it['name']!r}: no process left (launcher exit code={rc if rc is not None else 'n/a'}); "
                     + ("cooldown started" if self.o_autocd.get()
                        else "cooldown NOT started: option 'Start cooldown on self-close' is off"))
            self.tray_notify("notify_exit", "Program closed", it["name"])
            self.auto_on_exit(it)
            if self.o_autocd.get():
                cd = self.cd_sec(it)
                it["cooldown_until"] = now + cd if cd else 0
                it["cooldown_total"] = cd
        left = it["cooldown_until"] - now
        if it["cooldown_until"] and left <= 0:
            it["cooldown_until"] = 0
            self._pulse[iid] = now + 4                     # 9B.8: پالس سبز پایان کول‌داون
            self._dirty = True
            self._beep = True
            self.tray_notify("notify_cooldown", "Cooldown finished", it["name"])
            if auto_cfg(it)["start_after_cooldown"]:
                self._auto_due[it["id"]] = (now + max(3, auto_cfg(it)["start_delay_s"]), "cooldown ended")
        if left > 0:
            return "soon" if left <= WARN_SEC else "cooldown"
        return "idle"

    def update_rows(self):
        now = time.time()
        order = {r: n for n, r in enumerate(self.tree.get_children())}      # 10.4: شماره‌ی ردیف برای زبرا
        hov = getattr(self, "_hover_iid", None)
        counts = {"running": 0, "cooldown": 0, "soon": 0, "idle": 0}
        acc_names = {a["id"]: (a.get("name") or a.get("address") or "?")
                     for a in self.tstore.data.get("accounts", [])}
        cc_cache = {}                                   # 10.5: کد کشور هر ref فقط یک‌بار در هر تیک
        pulse = pulse_on(now, self.fx_level()) and self.state() not in ("iconic", "withdrawn")      # 10.6: پالس Running روی همین تیک
        changed = []
        for it in self.items:
            iid = it["id"]
            if not self.tree.exists(iid):
                continue
            old_st = self.states.get(iid)
            st = self.compute_state(it, now)
            self.states[iid] = st
            if old_st is not None and old_st != st:
                changed.append(iid)                     # 10.6: هایلایت fade بعد از این حلقه
            counts[st] += 1
            left = self.cooldown_left(it)
            self.tree.set(iid, "name", self.group_label(it))
            self.tree.set(iid, "status", status_chip(st, pulse))
            self.tree.set(iid, "elapsed", fmt(now - it["run_start"]) if st == "running" else "")
            self.tree.set(iid, "cooldown", cooldown_bar(self.cooldown_fraction(it), fmt(left)) if st in ("cooldown", "soon") else "")
            self.tree.set(iid, "tunnel", self.tunnel_cell(it, acc_names, cc_cache))
            self.tree.set(iid, "net", net_badge(self.net_kind(it)))
            self.tree.item(iid, tags=(row_tag(st, order.get(iid, 0), iid == hov),))
            if st == "running" and iid in self.tunnel_live:
                try:
                    self.tunnel_learn(it)
                except Exception as e:
                    self.log(f"tunnel_learn error: {e}")
            if it.get("fw") and st != "running" and self.grace.get(iid, 0) <= now:
                self.fw_remove(it)      # برنامه بسته شده -> قانون‌های فایروالش پاک بشن
            elif it.get("fw") and st == "running":
                self.fw_cover_tree(it)
        if self.settings.get("group_apps"):                  # NW2: عضو در حال اجرا بیرون از گروه بسته دیده شود
            sig = tuple(i["id"] for i in self.items if self.states.get(i["id"]) == "running")
            if sig != getattr(self, "_group_sig", None) and not getattr(self, "_dnd", None):
                self._group_sig = sig
                self.apply_tag_filter()
        if changed:
            self.row_flash(changed)
        if self._dirty:
            self._dirty = False
            self.save_soon()
        if self._beep:
            self._beep = False
            if self.o_beep.get():
                self.beep()
        self.tunnel_tick()
        self.sel_actions_sync()                 # باز/بسته شدن برنامه‌ی انتخابی: کلیدهای اجرا و بستن
        self.view_refresh()
        self._counts = counts
        self.refresh_title()
        self.tray_refresh()
        self.hist_observe()

    def tunnel_cell(self, it, acc_names=None, cc_cache=None):
        """10.5: متن بج ستون Tunnel (نشان + کد کشور + نام)؛ خالی = مستقیم. خطای جانبی جدول را نمی‌شکند."""
        label = self.tunnel_label(it, acc_names)
        if not label:
            return ""
        ref = self.tunnel_ref(it) or ""
        kind = ("manual" if ref == "manual" else "chain" if str(ref).startswith(CHAIN_PREFIX)        # TN1
                else "group" if str(ref).startswith(GROUP_PREFIX) else "account")
        if kind in ("manual", "group") or label in ("(group missing)", "(account missing)"):
            label = state_fa(label)          # Y2: فقط برچسب‌های ثابت (پروکسی دستی، Auto، «پیدا نشد»)؛ نام اکانت‌ها/زنجیره‌ها ترجمه نمی‌شود (قبلا در tunnel_label شده)
        cc = ""
        if kind not in ("manual", "chain") and self.settings.get("icon_flag", True):       # TN1: زنجیره پرچم ثابت ندارد
            try:
                if cc_cache is not None and ref in cc_cache:
                    cc = cc_cache[ref]
                else:
                    cc = self.flag_cc(it)
                    if cc_cache is not None:
                        cc_cache[ref] = cc
            except Exception:
                cc = ""
        badge = tunnel_badge(label, cc, kind)
        if kind == "chain":                              # CH9: زنجیره‌ی خراب در ردیف خود برنامه دیده شود
            c = find_chain(self.tstore.data, ref)
            n, why = self.chain_break(c) if c else (0, "")
            if n:
                return f"\u26d4 {badge} - " + fa_text("Blocked at hop {0}: {1}").format(n, fa_text(why))
        return badge

    def beep(self):
        try:
            import winsound
            winsound.MessageBeep(winsound.MB_ICONASTERISK)
        except Exception:
            self.bell()

    def tick(self):
        try:
            self.rescan()
            self.update_rows()
            self.auto_tick()
        except Exception as e:   # هیچ‌وقت حلقه‌ی تایمر نباید بمیره
            try:
                self.flash(fa_text('Update error: {0}').format(e))
            except Exception:
                pass
        self.after(1000, self.tick)

    # ---------- drag & drop (جابه‌جا کردن ردیف‌ها) ----------
    def dnd_press(self, e):
        self.close_editor(True)
        self.rename_cancel()
        self._dnd = None
        if self.tree.identify_region(e.x, e.y) not in ("cell", "tree"):
            return
        iid = self.tree.identify_row(e.y)
        if iid:
            # U7: انتخابِ قبل از این کلیک (بایندینگ ویجت پیش از بایندینگ کلاس Treeview اجرا می‌شود)
            was = self.tree.selection() == (iid,) and not e.state & 0x5
            self._dnd = {"iid": iid, "y0": e.y, "on": False, "was": was}

    def dnd_slot(self, y):
        """(جای درج بین بچه‌های فعلی، y پیکسلی خط نشانگر)"""
        kids = list(self.tree.get_children())
        if not kids:
            return 0, None
        iid = self.tree.identify_row(y)
        if iid:
            bb = self.tree.bbox(iid)
            idx = kids.index(iid)
            if bb:
                bx, by, bw, bh = bb
                return (idx + 1, by + bh) if y > by + bh / 2 else (idx, by)
            return idx, None
        if y > self.tree.winfo_height() / 2:
            bb = self.tree.bbox(kids[-1])
            return len(kids), (bb[1] + bb[3] if bb else None)
        bb = self.tree.bbox(kids[0])
        return 0, (bb[1] if bb else None)

    def dnd_motion(self, e):
        d = self._dnd
        if not d:
            return None
        if not d["on"]:
            if abs(e.y - d["y0"]) < 6:
                return None
            d["on"] = True
            self.tree.configure(cursor="fleur")
        h = self.tree.winfo_height()
        if e.y < 24:
            self.tree.yview_scroll(-1, "units")
        elif e.y > h - 24:
            self.tree.yview_scroll(1, "units")
        _, ypix = self.dnd_slot(e.y)
        if ypix is None:
            self.dnd_line.place_forget()
        else:
            self.dnd_line.place(x=0, y=max(0, ypix - 1), relwidth=1, height=2)
        return "break"

    def dnd_release(self, e):
        d, self._dnd = self._dnd, None
        self.dnd_line.place_forget()
        self.tree.configure(cursor="")
        if not d:
            return None
        if not d["on"]:                     # درگ نبود، کلیک ساده‌ست
            if self.group_marker_hit(e, d["iid"]):
                self.group_toggle(d["iid"])
                return None
            # CF3: مثل نوار وظیفه؛ تک‌کلیک روی نام/آیکون برنامه‌ی باز = آوردن پنجره‌اش (بدون Ctrl/Shift)
            front = (self.states.get(d["iid"]) == "running" and not e.state & 0x5
                     and self.tree.identify_row(e.y) == d["iid"]
                     and (self.tree.identify_region(e.x, e.y) == "tree" or self.col_name_at(e.x) == "name"))
            if not front and d.get("was") and self.tree.identify_row(e.y) == d["iid"] and self.col_name_at(e.x) == "name":
                iid = d["iid"]
                self.rename_later(iid, lambda: self.edit_cell(iid, "name"))
            self.cell_click(e, d["iid"])
            if front:
                self.activate(d["iid"], quiet=True)
            return None
        slot, _ = self.dnd_slot(e.y)
        kids = list(self.tree.get_children())
        src = kids.index(d["iid"])
        if slot > src:
            slot -= 1
        if slot != src:
            self.tree.move(d["iid"], "", slot)
            self.sync_order()
        return "break"

    # ---------- کلیک روی سلول‌ها ----------
    def visible_cols(self):
        hidden = self.settings.get("hidden_cols", [])
        return [c for c in ALL_COLS if c not in hidden]

    def col_name_at(self, x):
        c = self.tree.identify_column(x)
        try:
            n = int(c[1:])
        except ValueError:
            return None
        cols = self.visible_cols()
        return cols[n - 1] if 1 <= n <= len(cols) else None

    def flash(self, msg, sec=4, level="notice", key=None, many=None):
        """Y14: level = info (قابل خاموش از Settings) | notice (پیش‌فرض، همیشه نشان داده می‌شود) | warn | error | safety (همیشه، بدون ادغام).
        key/many: پیام‌های هم‌کلید در ۱.۵ ثانیه یکی می‌شوند (many = قالب با {n})."""
        msg = self.notify_gate(msg, level, key, many)
        if msg is None:
            return
        msg = fa_msg(msg)                                # V4: ترجمه در نقطه‌ی نمایش
        self._flash = (msg, time.time() + sec)
        self.refresh_title()
        self.toast(msg, sec)                            # 10.6: toast با fade کنار عنوان
        try:
            if self.mini_active():                      # Y14: همان پیام در حباب Mini (پنجره‌ی اصلی ممکن است مخفی باشد)
                self.mini_toast(msg, sec)
        except Exception:
            pass
        self.busy_sync()                                # ساعت شنی همین حالا، پیش از کارِ قفل‌کننده

    def cell_click(self, e, iid):
        if e.state & 0x5 or self.tree.identify_row(e.y) != iid:   # Shift/Ctrl فقط انتخاب است
            return
        it = self.get(iid)
        if not it:
            return
        col = self.col_name_at(e.x)
        st = self.states.get(iid, "idle")
        if col == "elapsed":
            if st == "running":
                self.edit_cell(iid, "elapsed")
            else:
                self.set_run(it, 0)
                self.flash(fa_text('"{0}": the run timer started now (click again to edit)').format(it['name']))
        elif col == "cooldown":
            if self.cooldown_left(it) > 0:
                self.edit_cell(iid, "cooldown")
            else:
                cd = self.cd_sec(it)
                self.set_cooldown(it, cd)
                extra = fa_text('  (the program is still Running; it turns red after it closes)') if st == "running" else ""
                self.flash(fa_text('"{0}": cooldown {1} started (click again to edit){2}').format(it['name'], fmt(cd), extra))
        elif col in ("target", "start_in"):
            txt = it.get(col, "")
            if txt:
                self.clipboard_clear()
                self.clipboard_append(txt)
                self.flash(fa_text('{0} copied: {1}').format(COL_TITLES[col], txt))

    # ---------- U7: تغییر نام با کلیک روی نامِ ردیف انتخاب‌شده (مثل ویندوز) ----------
    def rename_later(self, iid, open_editor):
        """با مکثِ دابل‌کلیک؛ دابل‌کلیک یا کلیک بعدی آن را لغو می‌کند."""
        self.rename_cancel()

        def go():
            self._rename_job = None
            if self.tree.selection() == (iid,) and self.focus_displayof() is not None:
                open_editor()
        self._rename_job = self.after(550, go)

    def rename_cancel(self):
        job = getattr(self, "_rename_job", None)
        self._rename_job = None
        if job:
            self.after_cancel(job)

    def on_double(self, e):
        self.rename_cancel()
        self.close_editor(True)
        region = self.tree.identify_region(e.x, e.y)
        if region not in ("cell", "tree"):
            return
        iid = self.tree.identify_row(e.y)
        col = self.col_name_at(e.x)
        if not iid or self.group_marker_hit(e, iid):
            return
        if col == "name" or region == "tree":
            self.activate(iid)
        elif col == "notes":
            self.edit_cell(iid, "notes")

    def activate(self, iid, quiet=False):
        """Running -> بیار بالا (Restore اگه مینیمایزه)؛ وگرنه اجرا کن."""
        it = self.get(iid)
        if not it:
            return
        if self.states.get(iid) != "running":
            self.start(iid)
            return
        pids = set(self.pids.get(iid, []))
        proc = self.procs.get(iid)
        if proc is not None and proc.poll() is None:
            pids.add(proc.pid)
        ok = False
        if IS_WIN and pids:
            try:
                ok = bring_to_front(pids)
            except Exception:
                ok = False
        if ok and quiet:                                  # CF3: تک‌کلیک بی‌پیام
            return
        self.flash(fa_text('"{0}" was brought to front').format(it['name']) if ok else
                   fa_text('"{0}": no window found (it may be in the tray or its process was not detected; check the Process field)').format(it['name']))

    # ---------- ادیت داخل سلول ----------
    def edit_cell(self, iid, col):
        self.close_editor(True)
        it = self.get(iid)
        bb = self.tree.bbox(iid, col)
        if not it or not bb:
            return
        now = time.time()
        if col == "elapsed":
            init = fmt(now - it["run_start"]) if it["run_start"] else "0:00:00"
        elif col == "cooldown":
            init = fmt(self.cooldown_left(it))
        elif col == "name":
            init = it.get("name", "")
        else:
            init = it.get("notes", "")
        self.cell_editor(self.tree, iid, col, init, bb)

    def cell_editor(self, parent, iid, col, init, bb):
        """کادر ویرایش درجا (جدول یا نمای آیکون): Enter = ثبت، Esc = لغو."""
        x, y, w, h = bb
        var = tk.StringVar(value=init)
        ed = EditEntry(parent, var)
        ed.place(x=x, y=y, width=w, height=h)
        ed.update_idletasks()
        ed.focus_force()
        ed.select_range(0, "end")
        state = {"open": True}

        def done(apply):
            if not state["open"]:
                return
            state["open"] = False
            self._editor_done = None
            val = var.get()
            ed.destroy()
            parent.focus_set()
            if apply:
                self.commit_cell(iid, col, val)

        self._editor_done = done
        ed.bind("<Return>", lambda ev: done(True))
        ed.bind("<Escape>", lambda ev: done(False))
        ed.bind("<FocusOut>", lambda ev: done(True))

    def close_editor(self, apply=True):
        if self._editor_done:
            self._editor_done(apply)

    def commit_cell(self, iid, col, val):
        it = self.get(iid)
        if not it:
            return
        if col == "notes":
            it["notes"] = val
            self.tree.set(iid, "notes", val)
            self.save_soon()
            return
        txt = val.strip()
        if col == "name":                                   # U7
            if txt and txt != it["name"]:
                it["name"] = txt
                self.tree.set(iid, "name", txt)
                self.save()
                self.view_refresh()
            return
        secs = parse_duration(txt) if txt else None
        if txt and secs is None:
            self.flash(fa_text('Invalid time (e.g. 1:30:00 or 90 or 1h30m)'))
            return
        if col == "elapsed":
            self.clear_run(it) if not txt else self.set_run(it, secs)
        else:
            self.set_cooldown(it, secs or 0)

    # ---------- ستون‌ها / پنل‌ها ----------
    def apply_columns(self):
        self.close_editor(True)
        self.settings["hidden_cols"] = [c for c in HIDEABLE if not self.col_vars[c].get()]
        self.tree.configure(displaycolumns=self.visible_cols())
        self.save_soon()

    def sync_order(self, manual=True):
        if manual:
            self.settings["arranged"] = False      # ترتیب دستی = Custom جدید
            self.update_sort_heading()
        by_id = {i["id"]: i for i in self.items}
        vis = [i for i in self.tree.get_children() if i in by_id]
        self.items = [by_id[i] for i in merge_visible_order([i["id"] for i in self.items], vis)]
        self.save_soon()
        self.view_refresh()

    def arrange_by(self, key, desc=None):
        """مرتب‌سازی یک‌باره‌ی لیست و ذخیره‌ی ترتیب (9B.10)."""
        by_id = {i["id"]: i for i in self.items}
        rank = {"running": 0, "soon": 1, "cooldown": 2}
        kids = [i for i in self.tree.get_children() if i in by_id]
        if key != "Custom" and not self.settings.get("arranged"):
            self.settings["custom_order"], self.settings["arranged"] = [i["id"] for i in self.items], True
        custom = {iid: n for n, iid in enumerate(self.settings.get("custom_order") or [])}
        if key == "Custom" and not self.settings.get("arranged"):
            return
        fn = {"Running time": lambda i: by_id[i].get("run_start") if self.states.get(i) == "running"
              and by_id[i].get("run_start") else float("inf"),      # قدیمی‌ترین اجرا = بیشترین زمان، اول
              "Custom": lambda i: custom.get(i, len(custom)),
              "Name": lambda i: str(by_id[i].get("name", "")).casefold(),
              "Status": lambda i: rank.get(self.states.get(i), 3),
              "Tag": lambda i: (str((by_id[i].get("tags") or ["\uffff"])[0]).casefold(), str(by_id[i].get("name", "")).casefold()),
              "Cooldown left": lambda i: self.cooldown_left(by_id[i]) or float("inf"),
              # تونل‌شده‌ها اول، بعد آزادها؛ داخل هر گروه بر اساس کشور و بعد نام
              "Tunnel / Free": lambda i: (0 if self.tunnel_ref(by_id[i]) else 1, self.flag_cc(by_id[i]) or "~",
                                          str(by_id[i].get("name", "")).casefold()),
              "Net": lambda i: (0 if self.tunnel_ref(by_id[i]) else 1, str(by_id[i].get("name", "")).casefold()),
              "Date added": lambda i: by_id[i].get("added") or float("inf"),
              "Last run": lambda i: by_id[i].get("last_run") or float("inf"),   # صعودی = قدیمی‌تر اول؛ هرگز اجرانشده همیشه آخر
              "Target": lambda i: str(by_id[i].get("target", "")).casefold(),
              "Start in": lambda i: str(by_id[i].get("start_in", "")).casefold(),
              "Notes": lambda i: str(by_id[i].get("notes", "")).casefold(),
              "Country": lambda i: (self.flag_cc(by_id[i]) or "~", str(by_id[i].get("name", "")).casefold())}[key]
        if desc is None:
            desc = self.settings.get("sort_dir") == "desc"
        desc = bool(desc) and key != "Custom"
        inf = float("inf")
        vals = {iid: fn(iid) for iid in kids}
        miss = [iid for iid in kids if vals[iid] == inf]           # مقدارِ خالی همیشه آخر، چه صعودی چه نزولی
        rest = sorted((iid for iid in kids if vals[iid] != inf), key=vals.get, reverse=desc)
        for pos, iid in enumerate(rest + miss):
            self.tree.move(iid, "", pos)
        self.settings["sort_key"] = key
        self.settings["sort_dir"] = "desc" if desc else "asc"
        if key == "Custom":
            self.settings["arranged"] = False
        self.sync_order(manual=False)
        self.update_sort_heading()

    SORT_COLS = {"name": "Name", "status": "Status", "elapsed": "Running time", "cooldown": "Cooldown left",
                 "tunnel": "Tunnel / Free", "net": "Net", "target": "Target", "start_in": "Start in",
                 "notes": "Notes"}

    def sort_by_column(self, col):
        """M2.3: کلیک روی سرتیتر = مرتب‌سازی بر اساس همان ستون؛ کلیک دوم = برعکس."""
        key = self.SORT_COLS.get(col)
        if not key:
            return
        self.close_editor(True)
        same = bool(self.settings.get("arranged")) and self.settings.get("sort_key") == key
        desc = same and self.settings.get("sort_dir", "asc") == "asc"
        if hasattr(self, "v_sort_desc"):
            self.v_sort_desc.set(desc)
        self.arrange_by(key, desc)

    def sort_dir_changed(self):
        self.settings["sort_dir"] = "desc" if self.v_sort_desc.get() else "asc"
        if self.settings.get("arranged") and self.settings.get("sort_key") not in (None, "Custom"):
            self.arrange_by(self.settings["sort_key"])
        else:
            self.save_soon()

    def update_sort_heading(self):
        """نشانگر ▲/▼ روی سرتیتر ستونِ مرتب‌شده."""
        tree = getattr(self, "tree", None)
        if tree is None:
            return
        active = self.settings.get("sort_key") if self.settings.get("arranged") else None
        arrow = " ▼" if self.settings.get("sort_dir") == "desc" else " ▲"
        for c in ALL_COLS:
            tree.heading(c, text=COL_TITLES[c] + (arrow if active and self.SORT_COLS.get(c) == active else ""))

    def autostart_query(self):
        """وضعیت واقعی تسک ورود به ویندوز (نه فقط تنظیم ذخیره‌شده). -> True/False، یا None اگر معلوم نشد."""
        if not IS_WIN:
            return None
        try:
            return any(subprocess.run(["schtasks", "/Query", "/TN", name], capture_output=True, stdin=subprocess.DEVNULL,
                                      creationflags=NO_WINDOW, timeout=15).returncode == 0
                       for name in ("AppRoute", "ShortcutManager"))
        except (OSError, subprocess.SubprocessError):
            return None

    def autostart_sync(self):
        """تیک Start with Windows را با وضعیت واقعی ویندوز یکی می‌کند (تا بشود تسک باقی‌مانده را هم خاموش کرد)."""
        self.settings_vars()
        on = self.autostart_query()
        if on is None:
            return
        self.o_autostart.set(on)
        if on != bool(self.settings.get("autostart")):
            self.settings["autostart"] = on
            self.save_soon()

    def apply_autostart(self):
        """11.5: تسک ورود به ویندوز با بالاترین دسترسی (بدون پنجره‌ی UAC)."""
        on = self.o_autostart.get()
        exe = sys.executable
        if exe.lower().endswith("python.exe") and os.path.exists(exe[:-10] + "pythonw.exe"):
            exe = exe[:-10] + "pythonw.exe"
        command = " ".join(x for x in (f'"{exe}"', self_args(), "--minimized") if x)
        args = (["/Create", "/F", "/SC", "ONLOGON", "/RL", "HIGHEST", "/TN", "AppRoute", "/TR", command]
                if on else ["/Delete", "/F", "/TN", "AppRoute"])
        try:
            old = subprocess.run(["schtasks", "/Delete", "/F", "/TN", "ShortcutManager"], capture_output=True,   # تسک نام قبلی
                           stdin=subprocess.DEVNULL, creationflags=NO_WINDOW, timeout=30)
            r = subprocess.run(["schtasks", *args], capture_output=True, text=True, errors="replace",
                               stdin=subprocess.DEVNULL, creationflags=NO_WINDOW, timeout=30)
            ok = r.returncode == 0 or (not on and (old.returncode == 0 or self.autostart_query() is False))   # تسکی نبود = خاموش است
            err = "" if ok else (r.stderr or r.stdout or "schtasks failed").strip()
        except (OSError, subprocess.SubprocessError) as e:
            err = str(e)
        if err:
            self.o_autostart.set(not on)
            messagebox.showerror("Start with Windows", fa_text('Failed (Administrator rights are probably needed):\n') + err)
            return
        self.settings["autostart"] = on
        self.save()
        self.log(f"autostart: {'on' if on else 'off'}")

    def move_selected(self, delta):
        sel = self.tree.selection()
        if not sel:
            return
        kids = list(self.tree.get_children())
        i = kids.index(sel[0])
        j = i + delta
        if 0 <= j < len(kids):
            self.tree.move(sel[0], "", j)
            self.sync_order()
            self.tree.see(sel[0])

    # ---------- منوی راست‌کلیک / کپی ردیف ----------
    def row_popup(self, e):
        if self.tree.identify_region(e.x, e.y) == "heading":
            try:                                              # Y10: «What is this column?» بالای منوی هدر
                self.help_menu_sync(self.view_menu, self.col_name_at(e.x))
            except Exception as ex:
                self.log(f"help menu: {type(ex).__name__}")
            self.view_menu.tk_popup(e.x_root, e.y_root)
            self.after(400, lambda: self.help_menu_sync(self.view_menu, None))      # منوی View در نوار منو بدون آیتم اضافه بماند
            return
        iid = self.tree.identify_row(e.y)
        if not iid:
            self.empty_menu.tk_popup(e.x_root, e.y_root)
            return
        if iid not in self.tree.selection():
            self.tree.selection_set(iid)
        self.tree.focus(iid)
        self.row_menu_popup(iid, e.x_root, e.y_root)

    def row_menu_popup(self, iid, x, y):
        it = self.get(iid)
        self.v_row_proxy.set(it.get("proxy", "") if it else "")
        self.v_row_tunnel.set(it.get("tunnel", "") if it else "")
        if getattr(self, "v_row_nocd", None) is not None:                  # CD1
            sel = self.selected_items()
            self.v_row_nocd.set(bool(sel) and all(i.get("no_cooldown") for i in sel))
        running = [self.states.get(i["id"]) == "running" for i in self.selected_items()]      # MN3 (0 = Start, 1 = Kill, 2 = Restart)
        self.row_menu.entryconfigure(0, state="disabled" if running and all(running) else "normal")
        self.row_menu.entryconfigure(1, state="normal" if any(running) else "disabled")
        self.row_menu.entryconfigure(2, state="normal" if any(running) else "disabled")
        self.cfs_menu_sync()                                             # CF2 (386)
        self.row_menu.tk_popup(x, y)

    def copy_field(self, field):
        it = self.selected()
        if it:
            self.clipboard_clear()
            self.clipboard_append(it[field])

    def tree_hscroll(self, e):
        """Shift + چرخ موس = اسکرول افقی جدول."""
        self.close_editor(True)
        lo, hi = self.tree.xview()
        if hi - lo < 1.0:
            step = max(0.02, (hi - lo) * 0.15)
            self.tree.xview_moveto(lo + (-step if e.delta > 0 else step))
        return "break"

    def tree_nav(self, key):
        """Home / End / PageUp / PageDown روی جدول (انتخاب ردیف + اسکرول)."""
        kids = list(self.tree.get_children())
        if not kids:
            return "break"
        self.close_editor(True)
        sel = self.tree.selection()
        i = kids.index(sel[0]) if sel and sel[0] in kids else 0
        rowh = self.icon_px() + 8 if self.settings.get("view_mode") == "icontable" else 24
        page = max(1, self.tree.winfo_height() // rowh - 1)
        j = {"Home": 0, "End": len(kids) - 1, "Prior": i - page, "Next": i + page}[key]
        j = max(0, min(len(kids) - 1, j))
        self.tree.selection_set(kids[j])
        self.tree.focus(kids[j])
        self.tree.see(kids[j])
        return "break"

    def tree_ctrl(self, e):
        key = e.keycode if IS_WIN else {"z": 90, "y": 89}.get(e.keysym.lower())   # کیبورد فارسی هم کار کند
        if key in (90, 89):
            self.history_step(key == 90)
            return "break"
        k = EditEntry.VK.get(e.keycode) if IS_WIN else (e.keysym or "").lower()
        if k == "v":                                    # Ctrl+V: افزودن از حافظه‌ی ویندوز
            self.add_from_clipboard()
            return "break"
        if k == "c":
            items = self.selected_items()
            if items:
                self.clipboard_clear()
                self.clipboard_append("\n".join("\t".join([i["name"], i["target"], i["start_in"]]) for i in items))
            return "break"
        return None

    def open_location(self):
        it = self.selected()
        if not it or not IS_WIN:
            return
        p = exe_from_target(it["target"])
        if p and os.path.exists(p):
            subprocess.Popen(["explorer", "/select,", p])
        elif it["start_in"] and os.path.isdir(it["start_in"]):
            os.startfile(it["start_in"])

    # ---------- add / delete ----------
    def next_name(self):
        nums = [int(i["name"]) for i in self.items if i["name"].strip().isdigit()]
        return str(max(nums, default=0) + 1)

    def new_item(self, target="", start_in="", name=None):
        it = {"id": uuid.uuid4().hex, "name": name if name else self.next_name(), "target": target,
              "start_in": start_in, "process": "", "notes": "", "cooldown_until": 0, "cooldown_total": 0,
              "run_start": 0, "run_manual": False, "proxy": "", "fw": False, "px_paths": [],
              "tunnel": "", "local_direct": True, "direct_extra": "",
              "strict": False, "lock_paths": [], "icon": "", "added": time.time(), "last_run": 0}
        self.items.append(it)
        return it

    def duplicate_item(self):
        it = self.selected()
        if not it:
            return
        new = {"id": uuid.uuid4().hex, "name": it["name"] + " (copy)", "target": it["target"],
               "start_in": it["start_in"], "process": it.get("process", ""),
               "notes": it.get("notes", ""), "cooldown_until": 0, "cooldown_total": 0,
               "run_start": 0, "run_manual": False, "proxy": it.get("proxy", ""), "fw": False,
               "px_paths": list(it.get("px_paths", [])), "tunnel": it.get("tunnel", ""),
               "local_direct": it.get("local_direct", True), "direct_extra": it.get("direct_extra", ""),
               "strict": it.get("strict", False), "lock_paths": [], "icon": it.get("icon", ""),
               "tags": list(it.get("tags", [])), "added": time.time(), "last_run": 0}
        if isinstance(it.get("special"), dict):
            new["special"] = json.loads(json.dumps(it["special"]))
        if isinstance(it.get("adv"), dict):
            new["adv"] = dict(it["adv"])
        if it.get("cooldown_h"):
            new["cooldown_h"] = it["cooldown_h"]
        if it.get("no_cooldown"):
            new["no_cooldown"] = True
        self.items.insert(self.items.index(it) + 1, new)
        self.save()
        self.refresh_tree(select=new["id"])

    def delete_item(self):
        self.mini_guard()           # M6.1: دیالوگ تایید به پنجره‌ی کامل نیاز دارد
        items = self.selected_items()
        if not items:
            return
        names = fa_text(', ').join(f"«{i['name']}»" for i in items[:10]) + (" …" if len(items) > 10 else "")
        if not messagebox.askyesno(fa_text('Delete'), fa_text('Delete {0} programs?\n{1}').format(len(items), names) + (
                fa_text('\nLockdown is on: after deleting, a tunneled program connects freely (without tunnel).')
                if self.lockdown_on() and any(self.tunnel_ref(i) for i in items) else "")):
            return
        for it in items:
            if not self._drop_item(it):
                break
        self.save()
        self.refresh_tree()

    def _drop_item(self, it):
        if self.states.get(it["id"]) == "running":
            self.kill(it["id"], cooldown=False)
        if it.get("fw"):
            self.fw_remove(it)
        if not self.lock_remove(it):
            messagebox.showerror(fa_text('Delete'), fa_text('This program\'s "tunnel only" lock was not removed. Run the manager as Administrator.'))
            return False
        self.items.remove(it)
        self.rules_forget(it["id"])
        for d in (self.procs, self.grace, self.pids, self.first_ct, self.states, self.owned, self.launch,
                  self.watch, self.miss, self._app_cache, self._ignore, self._last_rc):
            d.pop(it["id"], None)
        self.job_close(it["id"])
        return True

    @staticmethod
    def _rule_key(r):
        return (r.get("type"), r.get("value"), r.get("action"))

    def rules_forget(self, iid):
        """RL10: id حذف‌شده از قانون‌ها پاک می‌شود؛ برای Undo یادش می‌ماند. قانون خالی غیرفعال می‌ماند."""
        hit = []
        with self.tstore.lock:
            for r in (self.tstore.data.get("routing") or {}).get("rules") or []:
                if r.get("scope") == "apps" and iid in (r.get("apps") or []):
                    r["apps"] = [x for x in r["apps"] if x != iid]
                    hit.append(self._rule_key(r))
        if hit:
            self.__dict__.setdefault("_rule_refs", {})[iid] = hit
            self.tstore.save()

    def rules_restore(self, iid):
        keys = self.__dict__.get("_rule_refs", {}).pop(iid, None)
        if not keys:
            return
        with self.tstore.lock:
            for r in (self.tstore.data.get("routing") or {}).get("rules") or []:
                if r.get("scope") == "apps" and self._rule_key(r) in keys and iid not in r.get("apps", []):
                    r["apps"] = r.get("apps", []) + [iid]
        self.tstore.save()

    def history_step(self, back=True):
        self.mini_guard()           # M6.1: ممکن است دیالوگ تایید نشان دهد
        title = "Undo" if back else "Redo"
        step = self.undo_log.plan(self.items, back)
        if not step:
            return
        new, removed, added = step
        if any(self.states.get(i["id"]) == "running" for i in removed):
            messagebox.showinfo(title, fa_text('This step deletes a running program. Close it first.'), parent=self)
            return
        if removed and not messagebox.askyesno(title, fa_text('Remove from the list? (a tunneled program becomes free afterwards)\n')
                                               + "\n".join(i["name"] for i in removed), parent=self):
            return
        for i in removed:
            if not self._drop_item(i):
                return
        unlocked = []
        for i in added:
            i.update(fw=False, run_start=0, run_manual=False)
            self.rules_restore(i["id"])
            if i.get("strict"):
                try:
                    self.lock_apply(i)
                except Exception:      # قفل دوباره ساخته نشد: به کاربر گفته می‌شود
                    unlocked.append(i["name"])
        self.items = new
        self.undo_log.commit(new, back)
        self.settings["arranged"] = False
        self.update_sort_heading()
        self.save()
        self.refresh_tree()
        self.log(f"{title.lower()}: +{len(added)} -{len(removed)}")
        if unlocked:
            messagebox.showwarning(title, fa_text('The "tunnel only" lock is not in place yet (Start builds it again):\n')
                                   + "\n".join(unlocked), parent=self)

