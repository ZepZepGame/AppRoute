def opera_port(session, key):
    ports = session.setdefault("opera_ports", {})
    if key not in ports:
        used = {session["clash_port"], session["mixed_port"], *ports.values(),
                *session.get("xray_ports", {}).values(), *session.get("psiphon_ports", {}).values()}
        port = free_port()
        while port in used:
            port = free_port()
        ports[key] = port
    return ports[key]


PSIPHON_GROUP_MAX = 3


def psiphon_live_ids(data, by_id, refs):
    """refs = مقصدهایی که همین الان استفاده می‌شوند -> id اکانت‌های سایفونی که پروسه لازم دارند (هر کدام یک هسته‌ی سنگین)."""
    out = set()
    for ref in refs:
        ref = str(ref or "")
        if ref.startswith(CHAIN_PREFIX):
            c = find_chain(data, ref)
            ref = str(((c or {}).get("hops") or [""])[0])
        if ref.startswith(GROUP_PREFIX):
            g = find_group(data, ref)
            if not g:
                continue
            pool = [by_id[i] for i in group_pool(data, g) if i in by_id]
            ps = [a for a in pool if a.get("protocol") == "psiphon"]
            if not g.get("members") and len(ps) < len(pool):      # گروه «همه/اشتراک»: فقط اگر خودش primary باشد
                ps = [a for a in ps if a["id"] == g.get("primary")]
            ps.sort(key=lambda a: (a["id"] != g.get("primary"), (a.get("delay_ms") or 0) <= 0, a.get("delay_ms") or 0))
            out.update(a["id"] for a in ps[:PSIPHON_GROUP_MAX])
        elif (by_id.get(ref) or {}).get("protocol") == "psiphon":
            out.add(ref)
    return out


def chain_build(data, refs, by_id, tags, skipped, session, xray_exe, xlinks, vias, olinks):
    """CH2: برای هر زنجیره کپی outbound حلقه‌های دوم به بعد با detour به حلقه‌ی قبل؛ تگ آخر = chain-<id>.
    حلقه‌ی اول همان outbound خود اکانت است. زنجیره‌ی خراب -> skipped (هرگز direct). -> [(dict, kind)]
    CH3: حلقه‌ی Xray به جای detour از ورودی محلی via-<tag> به حلقه‌ی قبل می‌رود (به xlinks و vias اضافه می‌شود)."""
    out = []
    for ref in refs:
        c = find_chain(data, ref)
        hops = list(c.get("hops") or []) if c else []
        why = chain_check(hops, by_id)[0] if c else "Chain not found"
        why = fa_text(why) if why else ""
        if not why and hops[0] not in tags:
            why = skipped.get(hops[0]) or fa_text("The first hop cannot be used")
        built, xl, vl, ol = [], [], [], []
        if not why:
            prev = tags[hops[0]]
            for n, hid in enumerate(hops[1:], 2):
                a = by_id[hid]
                tag = ref if n == len(hops) else f"{ref}-h{n}"
                try:
                    if a["protocol"] == "opera":          # OH8: پروکسی محلی از ورودی via- به حلقه‌ی قبل می‌رود
                        port, back = opera_port(session, tag), opera_port(session, "via:" + tag)
                        inbound = {"type": "mixed", "tag": f"via-{tag}", "listen": "127.0.0.1", "listen_port": back}
                        vl.append((inbound, {"inbound": [inbound["tag"]], "outbound": prev}, None))
                        provider, _sep, region = str(a.get("path") or "").partition(":")
                        ol.append({"id": hid, "port": port, "via": back, "provider": provider, "region": region})
                        built.append(({"type": "http", "tag": tag, "server": "127.0.0.1", "server_port": port},
                                      "outbound"))
                        prev = tag
                        continue
                    b = core_pref_apply(a, (data.get("settings") or {}).get("core_pref"), bool(xray_exe))
                    use_xray = resolve_core(b, bool(xray_exe)) == "xray"
                    if use_xray:
                        try:
                            o, xo = xray_link(session, b, tag)
                        except UnsupportedAccount:
                            if b is a:
                                raise
                            use_xray = False
                    if use_xray:
                        kind = "outbound"
                        inbound, helper = xray_via(session, xo)
                        xl.append((o, xo))
                        vl.append((inbound, {"inbound": [inbound["tag"]], "outbound": prev}, helper))
                    else:
                        o, kind = account_to_outbound(a, tag)
                        o["detour"] = prev
                except UnsupportedAccount as e:
                    why = str(e)
                    break
                built.append((o, kind))
                prev = tag
        if why:
            skipped[ref] = why
            continue
        out += built
        xlinks += xl
        vias += vl
        olinks += ol
        tags[ref] = ref
    return out


def build_singbox_config(data, mode="live", session=None, apps=None, opts=None):
    """کانفیگ sing-box می‌سازه.
    data = TunnelStore.data؛ mode = 'live' (TUN + قانون برنامه‌ها) | 'test' (فقط mixed + clash، همه‌ی اکانت‌ها، بدون TUN/Admin)؛
    session = {clash_port, mixed_port, secret}؛ apps = [{id, account (id یا 'manual'), paths, dirs, regex, local_direct,
    direct_extra, offline}]؛ opts = {log_level, tun_stack, tun_mtu, tun_strict_route, tun_ipv6, cfg_dir, manual_proxy,
    mixed_account, rule_apps {id آیتم: {paths, dirs, regex, inbound_only}} برای قانون‌های scope=apps}.
    -> (cfg, info)  info = {warnings, tags {acct_id: tag}, skipped {acct_id: علت}, rulesets {tag: محتوای فایل}}"""
    opts = dict(opts or {})
    apps = list(apps or [])
    routing = dict(ROUTING_DEFAULTS)
    routing.update(data.get("routing") or {})
    for k, v in TUN_DEFAULTS.items():
        opts.setdefault(k, v)
    cfg_dir = opts.get("cfg_dir") or CFG_DIR
    if not session or not all(k in session for k in ("clash_port", "mixed_port", "secret")):
        raise ConfigError(fa_text('Incomplete session (clash_port / mixed_port / secret)'))
    live = mode == "live"
    by_id = {a["id"]: a for a in data.get("accounts", [])}
    warnings, skipped, tags = [], {}, {}
    outbounds, endpoints = [], []
    mp = opts.get("manual_proxy")
    xray_exe = opts.get("xray_exe")                    # فاز XR: "" = نصب نیست
    if xray_exe is None:
        xray_exe = xray_exe_path() if os.path.isfile(xray_exe_path()) else ""
    xlinks, xhosts = [], []
    ps_exe = opts.get("psiphon_exe")                   # "" = در دسترس نیست
    if ps_exe is None:
        ps_exe = psiphon_exe_path() if psiphon_available() else ""
    plinks, olinks = [], []
    all_ref = (opts.get("tunnel_all_ref") or "") if live else ""      # P5: Tunnel entire system (اکانت/گروه/manual)

    # قانون‌های دلخواه فعال (اندیس در لیست، قانون، مچر)؛ scope = tunneled | apps | all
    known_rs = {rs.get("tag") for rs in routing.get("rule_sets") or [] if rs.get("tag") and rs.get("url")}
    custom, undefined_rs = [], 0
    # قانون‌های «تونل کل سیستم» (sys_rules) فقط وقتی روشن است اضافه می‌شوند
    for i, r in enumerate(list(routing.get("rules") or []) + (list(routing.get("sys_rules") or []) if all_ref else [])):
        m = _custom_rule_matcher(r)
        if not m:
            continue
        if any(t not in known_rs for t in m.get("rule_set", [])):
            undefined_rs += 1
            continue
        custom.append((i, r, m))
    wide = [c for c in custom if live and c[1].get("scope") in ("apps", "all")]
    # proxy برای ترافیک تونل‌نشده: اکانت System tunnel و اگر خاموش است اکانت پیش‌فرض
    fallback_ref = (all_ref or data.get("default_account") or "") if any(
        r.get("action", "proxy") == "proxy" for _i, r, _m in wide) else ""

    acct_rules = [(r, m) for _i, r, m in custom if live and r.get("scope") == "account" and r.get("accounts")]

    def acct_hit(r, ref):
        """RA1: آیا ref (اکانت، یا گروهی که یکی از این اکانت‌ها عضو آن است) مشمول قانون است؟"""
        ids = set(r["accounts"])
        if ref in ids:
            return True
        g = find_group(data, ref) if str(ref or "").startswith(GROUP_PREFIX) else None
        return bool(g) and any(a["id"] in ids for a in group_members(data, g))

    # --- کدوم اکانت‌ها لازمه ---
    if live:
        need = []
        for ap in apps:
            ref = ap.get("account")
            if ref and ref != "manual" and ref not in need:
                need.append(ref)
        mixed_acc = opts.get("mixed_account")
        if mixed_acc and mixed_acc != "manual" and mixed_acc not in need:
            need.append(mixed_acc)
        if all_ref and all_ref != "manual" and all_ref not in need:
            need.append(all_ref)
        if fallback_ref and fallback_ref != "manual" and fallback_ref not in need:
            need.append(fallback_ref)
        for ap in opts.get("idle_apps") or []:        # U18: اکانت آیتم‌های لیست‌شده‌ی غیر Running هم همیشه outbound دارن (بدون ری‌استارت)
            ref = ap.get("account")
            if ref and ref not in ("manual", "off") and ref not in need:
                need.append(ref)
        for ap in opts.get("inst_apps") or []:        # U19: پروفایل/اکانت‌های با پورت پروکسی اختصاصی
            ref = ap.get("account")
            if ref and ref not in ("manual", "off") and ref not in need:
                need.append(ref)
        need = sorted(dict.fromkeys(need), key=str)   # ترتیب ثابت: عوض شدن ترتیب برنامه‌های Running کانفیگ را عوض نکند
    else:
        need = [a["id"] for a in data.get("accounts", [])]
        need += [chain_ref(c) for c in data.get("chains") or [] if c.get("id")]
    auto_refs = [r for r in need if str(r).startswith(GROUP_PREFIX)]
    need = [r for r in need if r not in auto_refs]
    chain_refs = [r for r in need if str(r).startswith(CHAIN_PREFIX)]      # CH2
    need = [r for r in need if r not in chain_refs]
    for ref in chain_refs:                                 # حلقه‌ی اول outbound خودش را لازم دارد
        c = find_chain(data, ref)
        first = (c.get("hops") or [None])[0] if c else None
        if first in by_id and first not in need:
            need.append(first)
    for ref in auto_refs:                                  # اعضای گروه‌ها هم outbound لازم دارن
        g = find_group(data, ref)
        for aid in (group_pool(data, g) if g else []):
            if aid not in need:
                need.append(aid)
    # سایفون: فقط اکانتی که واقعا استفاده/تست می‌شود پروسه می‌گیرد (نه برنامه‌ی خاموش و نه همه‌ی اکانت‌ها در تست)
    ps_on = opts.get("ps_live_ids")                    # id برنامه‌های واقعا در حال اجرا (None = همه)
    if live:
        ps_want = psiphon_live_ids(data, by_id, [ap.get("account") for ap in apps if ps_on is None or ap.get("id") in ps_on]
                                   + [x.get("account") for x in opts.get("inst_apps") or []
                                      if ps_on is None or x.get("id") in ps_on]
                                   + [opts.get("mixed_account"), all_ref, fallback_ref, opts.get("connect_ref")])
    else:
        ps_want = set(opts.get("psiphon_ids") or ())
    for aid in need:
        a = by_id.get(aid)
        if a is None:
            skipped[aid] = fa_text('Account not found')
            continue
        if a["protocol"] == "opera":                  # OH6: socks/http محلی؛ فقط TCP
            port = opera_port(session, aid)
            provider, _sep, region = str(a.get("path") or "").partition(":")     # opera:EU یا hola:US
            olinks.append({"id": aid, "port": port, "provider": provider, "region": region})
            tags[aid] = acct_tag(a)
            outbounds.append({"type": "http", "tag": tags[aid], "server": "127.0.0.1", "server_port": port})
            continue
        if a["protocol"] == "psiphon":
            if aid not in ps_want:
                continue
            try:
                if not ps_exe:
                    raise UnsupportedAccount(fa_text("The Psiphon core is not available"))
                o, ent = psiphon_link(session, a)
            except UnsupportedAccount as e:
                skipped[aid] = str(e)
                continue
            plinks.append(ent)
            outbounds.append(o)
            tags[aid] = o["tag"]
            continue
        if a["protocol"] == "openvpn":
            try:
                # VG6c: تست عادی جداست (ovpn_probe؛ سرور مرده هسته‌ی تست را معطل نکند)؛ فقط حلقه‌های زنجیره ساخته می‌شوند
                if not live and aid not in (opts.get("openvpn_ids") or ()) and not any(aid in (c.get("hops") or []) for c in data.get("chains") or []):
                    raise UnsupportedAccount(fa_text("OpenVPN accounts are tested with the VPN Gate test"))
                o, kind = account_to_outbound(a)
            except UnsupportedAccount as e:
                skipped[aid] = str(e)
                continue
            endpoints.append(o)
            tags[aid] = o["tag"]
            continue
        try:
            b = core_pref_apply(a, (data.get("settings") or {}).get("core_pref"), bool(xray_exe))
            use_xray = resolve_core(b, bool(xray_exe)) == "xray"
            if use_xray:
                try:
                    o, xo = xray_link(session, b)
                except UnsupportedAccount:
                    if b is a:
                        raise
                    use_xray = False               # انتخاب کلی نشد: همان هسته‌ی خودکار
            if use_xray:
                kind = "outbound"
                xlinks.append((o, xo))
                xhosts.append(a["address"])
            else:
                o, kind = account_to_outbound(a)
        except UnsupportedAccount as e:
            skipped[aid] = str(e)
            continue
        (endpoints if kind == "endpoint" else outbounds).append(o)
        tags[aid] = o["tag"]
    vias = []                                              # CH3: (inbound, قانون مسیر، outbound کمکی Xray)
    for o, kind in chain_build(data, chain_refs, by_id, tags, skipped, session, xray_exe, xlinks, vias, olinks):     # CH2
        (endpoints if kind == "endpoint" else outbounds).append(o)
    for ref in auto_refs:
        g = find_group(data, ref)
        members = [tags[i] for i in group_pool(data, g)
                   if i in tags] if g else []
        if not members:
            pool = group_pool(data, g) if g else []
            if live and pool and all((by_id.get(i) or {}).get("protocol") == "psiphon" and i not in ps_want
                                     for i in pool):
                continue                                   # گروه سایفونی که الان کسی استفاده نمی‌کند: خطا نیست
            skipped[ref] = fa_text('Auto group not found or has no usable member')
            continue
        outbounds.append(group_outbound(g, members, tags.get(g.get("primary"))))
        tags[ref] = ref
    uses_manual = (any(ap.get("account") == "manual" for ap in apps) or opts.get("mixed_account") == "manual"
                   or all_ref == "manual")
    if uses_manual or (not live and mp):
        if not mp or not mp.get("host") or not mp.get("port"):
            if uses_manual and not opts.get("lockdown"):
                raise ConfigError(fa_text('Manual proxy is selected but not configured (Proxy settings)'))
        else:
            outbounds.append(manual_proxy_outbound(mp))
            tags["manual"] = MANUAL_TAG
    lock_extra = []          # Lockdown: برنامه‌هایی که تونلشون قابل استفاده نیست -> reject (نه direct)
    if live:                 # CH2: زنجیره‌ی خراب بدون Lockdown هم مسدود است و بقیه‌ی تونل کار می‌کند
        lock_extra = [ap for ap in apps if str(ap.get("account")).startswith(CHAIN_PREFIX) and ap["account"] not in tags]
        apps = [ap for ap in apps if ap not in lock_extra]
    if live and ps_on is not None:     # برنامه‌ی بسته‌ی سایفونی هسته ندارد: تا اجرا نشده مسدود است (نه direct)
        closed = [ap for ap in apps if ap.get("id") not in ps_on and ap.get("account") not in tags
                  and psiphon_live_ids(data, by_id, [ap.get("account")])]
        lock_extra += closed
        apps = [ap for ap in apps if ap not in closed]
    if live and opts.get("lockdown"):
        dead = [ap for ap in apps if ap.get("account") not in (None, "", "off") and ap.get("account") not in tags]
        if dead:
            lock_extra += dead
            apps = [ap for ap in apps if ap not in dead]
            warnings.append(fa_text('Lockdown: the tunnel of these programs cannot be used and their internet stays blocked: ') +
                            ", ".join(sorted({str(ap.get("id", "?")) for ap in dead})))
    elif live:
        bad = sorted({ap["account"] for ap in apps if ap.get("account") in skipped})
        if bad:
            raise ConfigError(fa_text('The account needed by the programs cannot be used: ') +
                              "; ".join(f"{b}: {skipped[b]}" for b in bad))
    for aid, why in skipped.items():
        warnings.append(fa_text('Account {0} was rejected: {1}').format(aid, why))
    all_tag = tags.get(all_ref) if all_ref else None          # None با all_ref پر = تونل قابل‌استفاده نیست -> reject (نه direct)
    if all_ref and not all_tag:
        warnings.append(fa_text('Tunnel entire system: the selected account/group cannot be used; internet of programs that are not freed stays blocked'))
    proxy_tags = [t for t in tags.values()]
    if not live and not proxy_tags:
        warnings.append(fa_text('No usable account'))

    # --- selector برای ترافیک mixed (دانلود ساب‌سکریپشن، AI، ...) — بدون ری‌استارت با Clash API عوض می‌شه ---
    sel_default = (tags.get(opts.get("mixed_account") or "") or tags.get(data.get("default_account") or "")
                   or (proxy_tags[0] if proxy_tags else "direct"))
    outbounds.append({"type": "selector", "tag": "proxy-select", "outbounds": (proxy_tags + ["direct"]) if proxy_tags else ["direct"],
                      "default": sel_default})
    outbounds.insert(0, {"type": "direct", "tag": "direct"})

    # --- DNS ---
    local_url = routing.get("dns_local") or "system"
    dns_servers = [{"type": "local", "tag": "dns-local"} if local_url == "system"
                   else dns_server_from_url(local_url, "dns-local", resolver="dns-local")]
    if local_url != "system":
        dns_servers[0].pop("domain_resolver", None)
    dns_rules = [{"domain_suffix": LOCAL_DNS_SUFFIXES, "server": "dns-local"}]
    if live:                                                       # X3: «آزادِ قطعی» — DNS خودش هم محلی (بدون تونل)
        dns_rules.append({"rule_set": ["apps-always-free"], "server": "dns-local"})
    if live and xray_exe:                      # فاز XR: DNS خود Xray و دامنه‌ی سرورهایش محلی (وگرنه بن‌بست)
        dns_rules.insert(0, {"process_path_regex": [exe_to_regex(xray_exe)], "server": "dns-local"})
        names = []
        for h in xhosts:
            try:
                ipaddress.ip_address(h)
            except ValueError:
                names.append(h.lower())
        if names:
            dns_rules.insert(1, {"domain": sorted(set(names)), "server": "dns-local"})
    if live and ps_exe:                        # DNS خود هسته‌ی Psiphon محلی (وگرنه بن‌بست)
        dns_rules.insert(0, {"process_path_regex": [exe_to_regex(ps_exe)], "server": "dns-local"})
    self_exe = opts.get("self_exe") or sys.executable
    opera_on = live and any(a.get("protocol") == "opera" and not str(a.get("path")).startswith("tor:")
                            for a in data.get("accounts", []))
    tor_on = live and any(a.get("protocol") == "opera" and str(a.get("path")).startswith("tor:")
                          for a in data.get("accounts", []))
    if opera_on:                              # OH3: نام API اپرا پیش از بالا آمدن تونل هم باید حل شود
        dns_rules.insert(0, {"domain_suffix": ["sec-tunnel.com"], "server": "dns-local"})
    hola_on = opera_on and any(a.get("protocol") == "opera" and str(a.get("path")).startswith("hola:")
                               for a in data.get("accounts", []))
    if hola_on:
        dns_rules.insert(0, {"domain_suffix": ["hola.org"], "server": "dns-local"})
    rulesets = {}            # tag -> محتوای rule-set
    used = []                # اکانت‌های (tag) که برنامه دارن
    groups = {}              # key (acct id یا 'manual') -> {"on": [...], "nl": [...]} الگوهای regex
    extras = []              # (tag, محتوا)
    blocks = []
    for ap in apps:
        key = ap.get("account")
        if not key or key == "off":
            continue
        pats = app_patterns(ap)
        if not pats:
            continue
        g = groups.setdefault(key, {"on": [], "nl": [], "st": []})
        g["on" if ap.get("local_direct", True) else "nl"].extend(pats)
        if ap.get("strict") or opts.get("lockdown"):
            g["st"].extend(pats)
        if ap.get("offline"):
            blocks.extend(pats)
        ex = parse_direct_extra(ap.get("direct_extra", ""))
        if ex:
            tag = "extra-" + str(ap.get("id", len(extras)))
            extras.append((tag, _ruleset_obj(pats, ex)))
    for ap in opts.get("idle_apps") or []:     # U18: آیتم لیست‌شده‌ی غیر Running: فقط ساختار (rule-set خالی)، الگوی برنامه نه
        key = ap.get("account")
        if not key or key == "off":
            continue
        groups.setdefault(key, {"on": [], "nl": [], "st": []})
        ex = parse_direct_extra(ap.get("direct_extra", ""))
        if ex:
            extras.append(("extra-" + str(ap.get("id", len(extras))), _ruleset_obj([], ex)))
    extras.sort(key=lambda x: x[0])           # ترتیب ثابت قانون‌ها
    if live and not groups and not apps:
        warnings.append(fa_text('No program is set to use the tunnel'))
    for key in sorted(set(list(groups) + ([opts.get("mixed_account")] if False else []))):
        tag = tags.get(key)
        if not tag:
            continue
        used.append((key, tag))
    rule_sets = []           # تعریف route.rule_set

    def add_rs(name, content):
        rulesets[name] = content
        rule_sets.append({"type": "local", "tag": name, "format": "source",
                          "path": os.path.join(cfg_dir, f"rs_{name}.json")})
    add_rs("apps-block", _ruleset_obj(sorted(set(blocks))))
    af_pats = sorted(set(app_patterns({"paths": list(opts.get("always_free") or [])})))
    add_rs("apps-always-free", _ruleset_obj(af_pats))            # X3: برنامه‌هایی که کاربر با Release «آزاد قطعی» کرده؛ ساختار ثابت (خالی = NEVER)
    locked = [p for ap in list(opts.get("locked_apps") or []) + lock_extra for p in app_patterns(ap)]
    add_rs("apps-locked", _ruleset_obj(sorted(set(locked))))     # «فقط تونل» ولی الان تونل نشده -> اینترنت ندارن
    free_pats = sorted({p for ap in (opts.get("free_apps") or []) for p in app_patterns(ap)}) if all_ref else []
    if all_ref:
        add_rs("apps-free", _ruleset_obj(free_pats))              # P5: برنامه‌های Free (tunnel=off) حتی با تونل کل سیستم direct می‌مونن
    for key, tag in used:
        add_rs(f"apps-{key}", _ruleset_obj(groups[key]["on"]))
        add_rs(f"apps-{key}-nl", _ruleset_obj(groups[key]["nl"]))
        add_rs(f"apps-{key}-st", _ruleset_obj(groups[key]["st"]))
        remote = routing["dns_remote"]
        if remote == "https://1.1.1.1/dns-query":       # پیش‌فرض قدیمی: اکانت Cloudflare Worker به 1.1.1.1 وصل نمی‌شود
            remote = "https://8.8.8.8/dns-query"
        dns_servers.append(dns_server_from_url(remote, f"dns-{key}", detour=tag))
        dns_rules.append({"rule_set": [f"apps-{key}", f"apps-{key}-nl"], "server": f"dns-{key}"})
    for tag, content in extras:
        add_rs(tag, content)
    # دامنه‌ی قانون‌های proxy «کل سیستم/انتخابی» از تونل resolve شود (DNS مخابرات آدرس جعلی می‌دهد)
    rules_tag = tags.get(fallback_ref) if fallback_ref else None
    named = [m for _i, r, m in wide if r.get("action", "proxy") == "proxy"
             and set(m) & {"domain", "domain_suffix", "domain_keyword", "domain_regex"}]
    if rules_tag and named:
        remote_rules = routing["dns_remote"]
        if remote_rules == "https://1.1.1.1/dns-query":
            remote_rules = "https://8.8.8.8/dns-query"
        dns_servers.append(dns_server_from_url(remote_rules, "dns-rules", detour=rules_tag))
        dns_rules += [dict(m, server="dns-rules") for m in named]
    rule_apps = opts.get("rule_apps") or {}
    for i, r, _m in wide:        # scope=apps: rule-set جدا برای هر قانون (خالی = NEVER، یعنی قانون غیرفعال)
        if r.get("scope") == "apps":
            pats = {p for iid in r.get("apps") or [] if not (rule_apps.get(iid) or {}).get("inbound_only")
                    for p in app_patterns(rule_apps.get(iid) or {})}
            add_rs(f"rule-{i}", _ruleset_obj(sorted(pats)))
    for rs in routing.get("rule_sets") or []:          # rule-setهای دلخواه (فقط وقتی کاربر تایید کرده و توی تنظیمات هست)
        if rs.get("tag") and rs.get("url"):
            rule_sets.append({"type": "remote", "tag": rs["tag"], "format": rs.get("format", "binary"), "url": rs["url"],
                              "download_detour": "direct", "update_interval": "7d"})
    # DNS سیستم را svchost می‌فرستد (قانون process_path به آن نمی‌خورد)؛ DNS مخابرات آدرس جعلی 10.10.34.x می‌دهد
    dns_key = opts.get("dns_account") if opts.get("dns_account") in dict(used) else (used[0][0] if used else None)
    dns_final = f"dns-{dns_key}" if live and dns_key else "dns-local"
    if all_tag:                                                    # P5: DNS بقیه‌ی سیستم هم از تونل می‌ره
        remote_all = routing["dns_remote"]
        if remote_all == "https://1.1.1.1/dns-query":
            remote_all = "https://8.8.8.8/dns-query"
        dns_servers.append(dns_server_from_url(remote_all, "dns-all", detour=all_tag))
        dns_final = "dns-all"
    dns = {"servers": dns_servers, "rules": dns_rules, "final": dns_final}
    if routing.get("domain_strategy") in DNS_STRATEGIES[1:]:        # 7.12: انتخاب صریح کاربر روی گزینه‌ی IPv6 غلبه می‌کنه
        dns["strategy"] = routing["domain_strategy"]
    else:                                       # پیش‌فرض: IPv4 (روی شبکه‌ی بدون IPv6 اتصال‌ها گیر می‌کردند)
        dns["strategy"] = "ipv4_only"

    # --- route ---
    fb_tag = tags.get(fallback_ref) if fallback_ref else None
    udp_off = opts.get("tun_udp") is False

    def rule_target(act, tag):
        if act == "block" or (act != "direct" and not tag):
            return {"action": "reject"}
        return {"outbound": "direct" if act == "direct" else tag}

    def rule_and(conds, **target):
        if len(conds) == 1:
            return dict(conds[0], **target)
        return {"type": "logical", "mode": "and", "rules": [dict(c) for c in conds], **target}
    if undefined_rs:
        warnings.append(fa_text('A routing rule points to an undefined rule_set and was skipped'))
    if fallback_ref and not fb_tag:
        warnings.append(fa_text('A proxy rule has no usable account; the traffic it matches is blocked'))
    rules = [{"action": "sniff"}, {"protocol": "dns", "action": "hijack-dns"},
             {"inbound": ["mixed-in"], "outbound": "proxy-select"}]
    mixed_ref = str(opts.get("mixed_account") or "")
    if live and mixed_ref.startswith(CHAIN_PREFIX) and mixed_ref not in tags:      # CH2: هرگز اکانت/مسیر دیگر
        rules[2] = {"inbound": ["mixed-in"], "action": "reject"}
    for r, m in acct_rules:                       # RA1: پورت پروکسی که به این اکانت وصل است
        if acct_hit(r, opts.get("mixed_account")):
            rules.insert(2, {"type": "logical", "mode": "and", "rules": [{"inbound": ["mixed-in"]}, dict(m)],
                             **({"action": "reject"} if r.get("action") == "block" else {"outbound": "direct"})})
    inst = sorted([x for x in (opts.get("inst_apps") or []) if live and x.get("port") and x.get("account")],
                  key=lambda x: str(x["id"]))
    for x in inst:      # U19: هر پورت اختصاصی دقیقا به اکانت خودش (اگر قابل استفاده نباشد reject، نه direct)
        t = tags.get(x["account"])
        if t:       # پورت اختصاصی: قانون‌های «کل سیستم» و «برنامه‌های انتخابی» قبل از مسیر خود پورت
            for r, m in acct_rules:               # RA1: قانون اکانت مقدم است
                if acct_hit(r, x["account"]):
                    act = r.get("action")
                    conds = [{"inbound": [f"inst-{x['id']}"]}, m]
                    if udp_off and act == "direct":
                        conds.append({"network": "udp", "invert": True})
                    rules.append(rule_and(conds, **rule_target(act, t)))
            for _i, r, m in wide:
                if r.get("scope") == "apps" and x["id"] not in (r.get("apps") or []):
                    continue
                act = r.get("action", "proxy")
                conds = [{"inbound": [f"inst-{x['id']}"]}, m]
                if udp_off and act == "direct":
                    conds.append({"network": "udp", "invert": True})
                rules.append(rule_and(conds, **rule_target(act, t)))
        rules.append({"inbound": [f"inst-{x['id']}"], **({"outbound": t} if t else {"action": "reject"})})
        if not t:
            warnings.append(fa_text('Profile {0}: the account cannot be used; its internet stays blocked').format(x['id']))
    if live:
        if xray_exe:          # فاز XR: جلوگیری از حلقه؛ قبل از Block/قفل/Tunnel entire system
            rules.insert(2, {"process_path_regex": [exe_to_regex(xray_exe)], "outbound": "direct"})
        if opera_on:          # OH3: اتصال خود برنامه به سرورهای Opera direct (بدون حلقه؛ در Lockdown از مبدأ TUN مجاز است)
            rules.insert(2, {"process_path_regex": [exe_to_regex(self_exe)], "network": "tcp",
                             "port": [443, 22222, 22225] if hola_on else [443], "outbound": "direct"})
        if tor_on:            # TO8: sm-tor به رله‌ها (هر پورتی) direct؛ بدون حلقه
            rules.insert(2, {"process_path_regex": [exe_to_regex(tor_exe_path())], "outbound": "direct"})
        if ps_exe:            # هسته‌ی Psiphon همیشه direct (بدون حلقه، در Lockdown و Tunnel entire system هم)
            rules.insert(2, {"process_path_regex": [exe_to_regex(ps_exe)], "outbound": "direct"})
        rules.append({"rule_set": ["apps-always-free"], "outbound": "direct"})           # X3: اول از همه؛ روی Block/قفل/گروه/dir-cover/Tunnel-all غلبه می‌کند
        rules.append({"rule_set": ["apps-block"], "action": "reject"})                    # Offline mode (9C.8)
        public = [{"ip_is_private": True, "invert": True}, {"domain_suffix": LOCAL_DNS_SUFFIXES, "invert": True}]

        def strict_rule(name, **action):
            return {"type": "logical", "mode": "and", "rules": [{"rule_set": [name]}] + public, **action}
        rules.append(strict_rule("apps-locked", action="reject"))
        # با قانون «کل سیستم/انتخابی»، مسیر Free بعد از قانون‌ها می‌آید تا قانون‌ها برنامه‌های Free را هم بگیرند
        free_rule = {"rule_set": ["apps-free"], "outbound": "direct"} if all_ref and free_pats else None
        if free_rule and not wide:
            rules.append(dict(free_rule))                                                 # P5: Free = direct صریح
        def acct_route(act):      # RA1: فقط ترافیکی که واقعا از این اکانت‌ها رد می‌شود
            for r, m in acct_rules:
                if r.get("action") != act:
                    continue
                mine = [k for k, _t in used if acct_hit(r, k)]
                conds = [dict(m)] + public
                if all_ref and acct_hit(r, all_ref):      # کل سیستم روی این اکانت: همه به‌جز بقیه‌ی اکانت‌ها و Free
                    skip = [n for k, _t in used if k not in mine for n in (f"apps-{k}", f"apps-{k}-nl")]
                    skip += ["apps-free"] if free_pats else []
                elif mine:
                    conds.append({"rule_set": [n for k in mine for n in (f"apps-{k}", f"apps-{k}-nl")]})
                    skip = []
                else:
                    continue
                skip += [t for t, _c in extras]
                if skip:
                    conds.append({"rule_set": skip, "invert": True})
                if udp_off and act == "direct":
                    conds.append({"network": "udp", "invert": True})
                rules.append(rule_and(conds, **rule_target(act, None)))
        acct_route("block")             # بستن قبل از «فقط تونل» امن است (هرگز direct نمی‌شود)
        for i, r, m in custom:          # TR2: قانون‌های بلاک روی ترافیک «فقط تونل»/Lockdown هم اثر دارند
            scope = r.get("scope") or "tunneled"
            if r.get("action", "proxy") != "block" or scope == "account":
                continue
            head = [{"rule_set": [f"rule-{i}"]}] if scope == "apps" else []
            for key, _tag in used:
                rules.append(rule_and(head + [{"rule_set": [f"apps-{key}-st"]}, dict(m)], action="reject"))
        for key, tag in used:       # 9A.1: قبل از همه‌ی استثناها و قانون‌های direct
            if opts.get("tun_udp") is False:
                rules.append({"network": "udp", "rule_set": [f"apps-{key}-st"], "action": "reject"})
            rules.append(strict_rule(f"apps-{key}-st", outbound=tag))
        for tag, _c in extras:                                                           # استثناهای هر برنامه -> direct
            rules.append({"rule_set": [tag], "outbound": "direct"})
        acct_route("direct")            # RA1: بعد از «فقط تونل»، تا آن را دور نزند
        for i, r, m in custom:          # قانون‌های دلخواه به ترتیب لیست (اولین قانونِ جور برنده است)
            act, scope = r.get("action", "proxy"), r.get("scope") or "tunneled"
            if scope == "account":              # RA1: بالاتر اعمال شده
                continue
            if scope == "tunneled":
                for key, tag in used:                     # (برنامه‌های این اکانت) AND (شرط قانون)
                    rules.append({"type": "logical", "mode": "and",
                                  "rules": [{"rule_set": [f"apps-{key}", f"apps-{key}-nl"]}, dict(m)], **rule_target(act, tag)})
                continue
            conds = ([{"rule_set": [f"rule-{i}"]}] if scope == "apps" else []) + [m]
            if udp_off and act != "block":                # UDP برنامه‌های تونل‌شده با این قانون‌ها دور زده نشود
                conds += [{"type": "logical", "mode": "and", "invert": True,
                           "rules": [{"network": "udp"}, {"rule_set": [f"apps-{key}", f"apps-{key}-nl"]}]}
                          for key, _tag in used]
            if act == "proxy":                            # برنامه‌ی تونل‌شده = اکانت خودش
                for key, tag in used:
                    rules.append(rule_and(conds + [{"rule_set": [f"apps-{key}", f"apps-{key}-nl"]}], outbound=tag))
            rules.append(rule_and(conds, **rule_target(act, fb_tag)))
        if free_rule and wide:
            rules.append(dict(free_rule))
        if opts.get("tun_udp") is False:                                                 # UDP/QUIC closed, never direct (no real-IP leak)
            for key, _tag in used:
                rules.append({"network": "udp", "rule_set": [f"apps-{key}-nl"], "action": "reject"})
        for key, tag in used:                                                            # برنامه‌های بدون local_direct: لوکالشون هم می‌ره تونل
            rules.append({"rule_set": [f"apps-{key}-nl"], "outbound": tag})
        if routing.get("bypass_lan"):
            rules.append({"ip_is_private": True, "outbound": "direct"})                   # 5.9: لوکال/LAN آزاد
            rules.append({"domain_suffix": LOCAL_DNS_SUFFIXES, "outbound": "direct"})
        if opts.get("tun_udp") is False:
            for key, _tag in used:
                rules.append({"network": "udp", "rule_set": [f"apps-{key}"], "action": "reject"})
        for key, tag in used:
            rules.append({"rule_set": [f"apps-{key}"], "outbound": tag})
    final_tag = "direct"
    if all_ref:                                                                           # P5: Tunnel entire system
        rules.append({"ip_is_private": True, "outbound": "direct"})                       # لوکال/LAN همیشه direct
        rules.append({"domain_suffix": LOCAL_DNS_SUFFIXES, "outbound": "direct"})
        if all_tag:
            final_tag = all_tag
        else:
            rules.append({"network": ["tcp", "udp"], "action": "reject"})
    rules[0:0] = [v[1] for v in vias]          # CH3: قبل از sniff/DNS و قانون direct خود xray.exe
    route = {"auto_detect_interface": True, "default_domain_resolver": "dns-local", "rules": rules, "final": final_tag}
    if rule_sets:
        route["rule_set"] = rule_sets
    inbounds = []
    if live:
        addr = ["172.19.0.1/30"] + (["fdfe:dcba:9876::1/126"] if opts["tun_ipv6"] else [])
        inbounds.append({"type": "tun", "tag": "tun-in", "interface_name": TUN_NAME, "address": addr,
                         "mtu": int(opts["tun_mtu"]), "auto_route": True, "strict_route": bool(opts["tun_strict_route"]),
                         "stack": opts["tun_stack"]})
    listen = "0.0.0.0" if live and opts.get("allow_lan") else "127.0.0.1"      # هسته‌ی تست هیچ‌وقت روی LAN باز نمی‌شه
    inbounds.append({"type": "mixed", "tag": "mixed-in", "listen": listen, "listen_port": int(session["mixed_port"])})
    for x in inst:                                                              # U19: همیشه فقط روی loopback
        inbounds.append({"type": "mixed", "tag": f"inst-{x['id']}", "listen": "127.0.0.1", "listen_port": int(x["port"])})
    inbounds += [v[0] for v in vias]
    cfg = {"log": {"level": opts.get("log_level") or "info", "timestamp": True}, "dns": dns, "inbounds": inbounds,
           "outbounds": outbounds, "route": route,
           "experimental": {"clash_api": {"external_controller": f"127.0.0.1:{int(session['clash_port'])}",
                                          "secret": session["secret"]}}}
    if endpoints:
        cfg["endpoints"] = endpoints
    xcfg = build_xray_config(xlinks, "warning" if live else "info", [v[2] for v in vias if v[2]]) if xlinks else None
    return cfg, {"warnings": warnings, "tags": tags, "skipped": skipped, "rulesets": rulesets, "xray": xcfg,
                 "opera": {"accounts": olinks} if olinks else None,
                 "psiphon": {"accounts": plinks} if plinks else None,
                 "xray_ids": [xo["tag"][len("acct-"):] for _so, xo in xlinks if xo["tag"].startswith("acct-")]}


def write_config_files(cfg_dir, name, cfg, info):
    """config + فایل‌های rule-set رو اتمیک می‌نویسه. -> مسیر config. (فایل config حاوی secret است؛ لاگ نشه)"""
    ensure_dir(cfg_dir)
    write_rulesets(cfg_dir, info["rulesets"])
    path = os.path.join(cfg_dir, name)
    side = xray_sidecar(path)
    if info.get("xray"):
        atomic_write_json(side, info["xray"], backup=False)
    elif os.path.exists(side):
        os.remove(side)
    oside = opera_sidecar(path)
    if info.get("opera"):
        atomic_write_json(oside, info["opera"], backup=False)
    elif os.path.exists(oside):
        os.remove(oside)
    pside = psiphon_sidecar(path)
    if info.get("psiphon"):
        atomic_write_json(pside, info["psiphon"], backup=False)
    elif os.path.exists(pside):
        os.remove(pside)
    atomic_write_json(path, cfg, backup=False)
    return path


def write_rulesets(cfg_dir, rulesets):
    """فقط وقتی محتوا عوض شده می‌نویسه (هسته فایل رو نگاه می‌کنه و بدون ری‌استارت بارگذاری می‌کنه). -> تعداد فایل‌های عوض‌شده."""
    ensure_dir(cfg_dir)
    n = 0
    for name, content in rulesets.items():
        p = os.path.join(cfg_dir, f"rs_{name}.json")
        if atomic_read_json_plain(p) != content:
            atomic_write_json(p, content, backup=False)
            n += 1
    return n


def atomic_read_json_plain(path):
    try:
        with open(path, "r", encoding="utf-8-sig") as f:
            return json.load(f)
    except (OSError, ValueError):
        return None


