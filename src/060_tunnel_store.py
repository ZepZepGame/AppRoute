# ---------- زنجیره (CH1): توابع خالص ----------
CHAIN_PREFIX = "chain-"
CHAIN_MIN, CHAIN_MAX = 2, 4
CHAIN_UDP_PROTOCOLS = ("hysteria2", "tuic", "wireguard")


def chain_ref(c):
    return CHAIN_PREFIX + str(c["id"])


def find_chain(data, ref):
    return next((c for c in data.get("chains") or [] if isinstance(c, dict) and c.get("id") and chain_ref(c) == ref), None)


def ovpn_tcp_only(a):
    """VG6c: همه‌ی سرورهای این اکانت OpenVPN روی TCP هستند؟ (شرط حلقه‌ی دوم به بعد)."""
    conf = (a.get("extra") or {}).get("ovpn") or {}
    remotes = conf.get("remotes") or [[None, None, conf.get("proto", "udp")]]
    return all(str(r[2]).startswith("tcp") for r in remotes)


def chain_check(hops, accounts):
    """hops = لیست id به ترتیب؛ accounts = {id: اکانت}. -> (خطا یا "", [کد هشدار: "slow" | "udp"])"""
    if not (CHAIN_MIN <= len(hops) <= CHAIN_MAX):
        return "A chain needs 2 to 4 accounts", []
    if any(str(h).startswith((CHAIN_PREFIX, "auto-")) or h == "manual" for h in hops):
        return "Chains and groups cannot be a hop of a chain", []
    if len(set(hops)) != len(hops):
        return "An account cannot be used twice in a chain", []
    if any(h not in accounts for h in hops):
        return "An account of this chain no longer exists", []
    if any(accounts[h].get("protocol") == "psiphon" for h in hops[1:]):
        return "Psiphon can only be the first hop", []
    if any(accounts[h].get("protocol") == "openvpn" and not ovpn_tcp_only(accounts[h]) for h in hops[1:]):
        return "An OpenVPN account after the first hop needs a TCP server", []
    warns = ["slow"] if len(hops) >= 3 else []
    if any(accounts[h].get("protocol") in CHAIN_UDP_PROTOCOLS for h in hops[1:]):
        warns.append("udp")
    return "", warns


class TunnelStore:
    """sm_data\\tunnel.json: اکانت‌ها، سابسکریپشن‌ها، گروه‌ها، روتینگ، تنظیمات هسته. thread-safe (RLock)."""
    VERSION = 1

    def __init__(self, path=None):
        self.path = path or os.path.join(SM_DIR, "tunnel.json")
        self.lock = threading.RLock()
        self.data = self.default_data()
        self.dpapi, self.broken = False, False        # 9C.11: tunnel.json با DPAPI رمز شده؟ / باز نشد (ذخیره قفل)

    @staticmethod
    def default_data():
        return {"version": TunnelStore.VERSION, "accounts": [], "subs": [], "groups": [], "routing": {},
                "core": {}, "default_account": "", "settings": {}, "guards": [], "blocked": [], "limits": [], "free_exe": [], "geo_me": {}, "presets": {}, "chains": [], "share_ids": {}}

    # --- ذخیره ---
    def load(self):
        raw = atomic_read_json(self.path, None)
        if isinstance(raw, dict) and DPAPI_KEY in raw:
            try:
                raw = dpapi_unwrap(raw)
                self.dpapi, self.broken = True, False
            except ValueError:
                raw, self.broken = None, True        # با این کاربر باز نمی‌شود: روی فایل چیزی نمی‌نویسیم
        d = self.normalize(raw)
        with self.lock:
            self.data = d

    @staticmethod
    def normalize(raw):
        d = TunnelStore.default_data()
        if isinstance(raw, dict):
            for k in d:
                if k in raw and isinstance(raw[k], type(d[k])):
                    d[k] = raw[k]
        accts = []
        for a in d["accounts"]:
            if isinstance(a, dict):
                accts.append(normalize_account(a))
        d["accounts"] = accts
        d["subs"] = [TunnelStore._norm_sub(s) for s in d["subs"] if isinstance(s, dict)]
        d["groups"] = [g for g in d["groups"] if isinstance(g, dict)]
        TunnelStore._hold(d)
        for k in ("guards", "blocked", "limits", "free_exe", "chains"):          # 9N: Guard/Block/Limit؛ X3: free_exe = «آزادِ قطعی» (فایل قدیمی بدون این کلیدها سالم لود می‌شه)
            d[k] = [x for x in d[k] if isinstance(x, dict)]
        return d

    def save(self):
        with self.lock:
            if self.broken:
                return False
            try:
                atomic_write_json(self.path, dpapi_wrap(self.data) if self.dpapi else self.data)
                return True
            except OSError:
                return False

    # --- اکانت‌ها ---
    @property
    def accounts(self):
        return self.data["accounts"]

    _index = None

    def get_account(self, aid):
        with self.lock:
            accts, index = self.accounts, self._index or {}
            n = index.get(aid)
            if n is None or n >= len(accts) or accts[n]["id"] != aid:       # لیست عوض شده: نمایه از نو
                index = self._index = {a["id"]: i for i, a in enumerate(accts)}
                n = index.get(aid)
            return None if n is None else accts[n]

    def add_accounts(self, accts, mode="skip"):
        """mode: skip = تکراری‌ها رد شن | replace = جایگزین (id و نتایج تست حفظ می‌شه). -> (added, skipped, replaced)"""
        added = skipped = replaced = 0
        with self.lock:
            index = {account_key(a): a for a in self.accounts}
            for a in accts:
                a = normalize_account(a)
                old = index.get(account_key(a))
                if old is None:
                    self.accounts.append(a)
                    index[account_key(a)] = a
                    added += 1
                elif mode == "replace":
                    keep = {k: old[k] for k in ("id", "delay_ms", "ping_ms", "last_test", "speed_down", "speed_up", "exit_ip",
                                                "country", "isp", "dns_info", "test_kind", "group", "sub_id", "geo")}
                    old.update(a)
                    old.update(keep)
                    replaced += 1
                else:
                    skipped += 1
        return added, skipped, replaced

    def remove_accounts(self, ids):
        ids = set(ids)
        with self.lock:
            n = len(self.accounts)
            self.data["accounts"] = [a for a in self.accounts if a["id"] not in ids]
            if self.data["default_account"] in ids:
                self.data["default_account"] = ""
            return n - len(self.accounts)

    def move_accounts(self, ids, delta):
        ids = set(ids)
        with self.lock:
            lst = self.accounts
            rng = range(len(lst)) if delta < 0 else range(len(lst) - 1, -1, -1)
            for i in rng:
                j = i + delta
                if lst[i]["id"] in ids and 0 <= j < len(lst) and lst[j]["id"] not in ids:
                    lst[i], lst[j] = lst[j], lst[i]

    def set_default(self, aid):
        with self.lock:
            if self.get_account(aid):
                self.data["default_account"] = aid

    # --- ذخیره برای بعد: اکانت‌های این اشتراک‌ها در sub["held"] می‌مانند، نه در accounts (نه تست، نه لیست) ---
    @staticmethod
    def _hold(data):
        """اکانت‌های فعالِ اشتراک‌های ذخیره را به held می‌برد. -> تعداد"""
        subs = {s["id"]: s for s in data["subs"] if s.get("reserve")}
        moved = [a for a in data["accounts"] if a.get("sub_id") in subs]
        if not moved:
            return 0
        keys = {sid: {account_key(x) for x in s["held"]} for sid, s in subs.items()}
        for a in moved:
            sid = a["sub_id"]
            k = account_key(a)
            if k not in keys[sid]:
                keys[sid].add(k)
                subs[sid]["held"].append(a)
        gone = {a["id"] for a in moved}
        data["accounts"] = [a for a in data["accounts"] if a["id"] not in gone]
        if data["default_account"] in gone:
            data["default_account"] = ""
        return len(moved)

    def hold_reserved(self):
        with self.lock:
            return self._hold(self.data)

    def set_reserve(self, sid, on):
        """تیک «ذخیره برای بعد». -> تعداد اکانت‌های منتقل‌شده"""
        with self.lock:
            sub = self.get_sub(sid)
            if not sub or sub["reserve"] == bool(on):
                return 0
            sub["reserve"] = bool(on)
            if on:
                n = self._hold(self.data)
            else:
                have = {account_key(a) for a in self.accounts}
                n = 0
                for a in sub["held"]:
                    k = account_key(a)
                    if k not in have:
                        have.add(k)
                        a["sub_id"] = sid
                        self.accounts.append(a)
                        n += 1
                sub["held"] = []
            sub["count"] = len(sub["held"]) if on else sum(1 for a in self.accounts if a["sub_id"] == sid)
            return n

    @staticmethod
    def _apply_held(sub, accts):
        """آپدیت اشتراک ذخیره: فقط held عوض می‌شود. -> (added, updated, removed, skipped)"""
        old = {account_key(a): a for a in sub["held"]}
        held, seen = [], set()
        added = updated = 0
        for a in accts:
            k = account_key(a)
            if k in seen:
                continue
            seen.add(k)
            prev = old.get(k)
            if prev is None:
                a["sub_id"] = sub["id"]
                held.append(a)
                added += 1
            else:
                keep = {x: prev[x] for x in ("id", "delay_ms", "ping_ms", "last_test", "speed_down", "speed_up", "exit_ip",
                                             "country", "isp", "dns_info", "test_kind", "group", "notes", "geo")}
                keep["core"] = prev.get("core", "auto")
                prev.update(a)
                prev.update(keep)
                prev["sub_id"] = sub["id"]
                held.append(prev)
                updated += 1
        gone = [a for k, a in old.items() if k not in seen]
        if sub["mode"] != "replace":
            held += gone
            gone = []
        sub["held"] = held
        return added, updated, len(gone), 0

    @staticmethod
    def _sub_done(sub, userinfo, count):
        sub["last_update"] = int(time.time())
        sub["last_error"] = ""
        sub["count"] = count
        if userinfo:
            sub["used"] = userinfo.get("upload", 0) + userinfo.get("download", 0)
            sub["total"] = userinfo.get("total", 0)
            sub["expire"] = userinfo.get("expire", 0)

    # --- زنجیره (CH1) ---
    def _chain_check(self, hops):
        return chain_check(hops, {a["id"]: a for a in self.accounts})

    def add_chain(self, name, hops):
        """-> (زنجیره, "") یا (None, خطا)"""
        with self.lock:
            err = self._chain_check(list(hops))[0]
            if err:
                return None, err
            c = {"id": uuid.uuid4().hex[:12], "name": str(name or "").strip() or "Chain", "hops": list(hops)}
            self.data.setdefault("chains", []).append(c)
            return c, ""

    def edit_chain(self, cid, name, hops):
        with self.lock:
            c = next((x for x in self.data.get("chains") or [] if x.get("id") == cid), None)
            if c is None:
                return None, "Chain not found"
            err = self._chain_check(list(hops))[0]
            if err:
                return None, err
            c["name"] = str(name or "").strip() or c.get("name") or "Chain"
            c["hops"] = list(hops)
            return c, ""

    def remove_chain(self, cid):
        with self.lock:
            old = self.data.get("chains") or []
            self.data["chains"] = [x for x in old if x.get("id") != cid]
            return len(old) != len(self.data["chains"])

    # --- سابسکریپشن ---
    @staticmethod
    def _norm_sub(s):
        s.setdefault("id", uuid.uuid4().hex[:12])
        s["name"] = str(s.get("name") or "Subscription")
        s["url"] = str(s.get("url") or "")
        s["enabled"] = bool(s.get("enabled", True))
        s["ua"] = str(s.get("ua") or "")
        s["filter"] = str(s.get("filter") or "")              # مثل v2rayN: regex include
        s["exclude"] = str(s.get("exclude") or "")
        try:
            s["interval_min"] = max(0, int(s.get("interval_min") or 0))
        except (TypeError, ValueError):
            s["interval_min"] = 0
        s["via"] = str(s.get("via") or "direct")               # direct | core | account:<id>
        s["mode"] = "merge" if s.get("mode") == "merge" else "replace"
        for k in ("last_update", "last_try", "used", "total", "expire", "count"):
            try:
                s[k] = int(s.get(k) or 0)
            except (TypeError, ValueError):
                s[k] = 0
        s["last_error"] = str(s.get("last_error") or "")
        s["reserve"] = bool(s.get("reserve"))
        held = s.get("held") if isinstance(s.get("held"), list) else []
        s["held"] = [normalize_account(a) for a in held if isinstance(a, dict)]
        return s

    def add_sub(self, name, url, **kw):
        s = self._norm_sub({"name": name, "url": url, **kw})
        with self.lock:
            self.data["subs"].append(s)
        return s

    def get_sub(self, sid):
        with self.lock:
            return next((s for s in self.data["subs"] if s["id"] == sid), None)

    def remove_sub(self, sid, remove_accounts=False):
        with self.lock:
            if not remove_accounts:                     # «اکانت‌ها بمانند»: ذخیره‌ها هم وارد لیست می‌شوند
                self.set_reserve(sid, False)
            self.data["subs"] = [s for s in self.data["subs"] if s["id"] != sid]
            if remove_accounts:
                self.remove_accounts([a["id"] for a in self.accounts if a["sub_id"] == sid])
            else:
                for a in self.accounts:
                    if a["sub_id"] == sid:
                        a["sub_id"] = ""

    def apply_sub_update(self, sid, accts, userinfo=None, error=""):
        """نتیجه‌ی دانلود رو اعمال می‌کنه. اکانت‌های دستی دست‌نخورده، اکانت همان (همان key) id و نتایج تستش را حفظ می‌کنه.
        mode=replace: اکانت‌های قدیمی این ساب که دیگه توی لیست نیستن حذف می‌شن | merge: نگه داشته می‌شن.
        -> (added, updated, removed, skipped_dups)"""
        with self.lock:
            sub = self.get_sub(sid)
            if not sub:
                return 0, 0, 0, 0
            if error:
                sub["last_error"] = error[:300]
                return 0, 0, 0, 0
            accts = filter_accounts(accts, sub["filter"], sub["exclude"])
            if sub["reserve"]:
                res = self._apply_held(sub, accts)
                self._sub_done(sub, userinfo, len(sub["held"]))
                return res
            mine = {account_key(a): a for a in self.accounts if a["sub_id"] == sid}
            others = {account_key(a) for a in self.accounts if a["sub_id"] != sid}
            added = updated = skipped = 0
            seen = set()
            for a in accts:
                k = account_key(a)
                if k in seen:
                    continue
                seen.add(k)
                if k in others:
                    skipped += 1
                    continue
                if k in mine:
                    old = mine[k]
                    keep = {x: old[x] for x in ("id", "delay_ms", "ping_ms", "last_test", "speed_down", "speed_up", "exit_ip",
                                                "country", "isp", "dns_info", "test_kind", "group", "notes", "geo")}
                    keep["core"] = old.get("core", "auto")
                    old.update(a)
                    old.update(keep)
                    old["sub_id"] = sid
                    updated += 1
                else:
                    a["sub_id"] = sid
                    self.accounts.append(a)
                    added += 1
            removed = 0
            if sub["mode"] == "replace":
                gone = [x["id"] for k, x in mine.items() if k not in seen]
                removed = self.remove_accounts(gone)
            self._sub_done(sub, userinfo, sum(1 for a in self.accounts if a["sub_id"] == sid))
            return added, updated, removed, skipped

    def subs_due(self, now=None):
        now = now or time.time()
        with self.lock:
            return [s for s in self.data["subs"] if s["enabled"] and s["interval_min"] > 0 and s["url"]
                    and now - s["last_update"] >= s["interval_min"] * 60
                    and now - s["last_try"] >= min(s["interval_min"] * 60, 300)]      # بعد از خطا حداقل 5 دقیقه صبر


