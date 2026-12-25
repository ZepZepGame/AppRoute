def build_singbox_config(data, mode="live", session=None, apps=None, opts=None):
    """کانفیگ sing-box می‌سازه.
    data = TunnelStore.data؛ mode = 'live' (TUN + قانون برنامه‌ها) | 'test' (فقط mixed + clash، همه‌ی اکانت‌ها، بدون TUN/Admin)؛
    session = {clash_port, mixed_port, secret}؛ apps = [{id, account (id یا 'manual'), paths, dirs, regex, local_direct,
    direct_extra, offline}]؛ opts = {log_level, tun_stack, tun_mtu, tun_strict_route, tun_ipv6, cfg_dir, manual_proxy,
    mixed_account}.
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
    all_ref = (opts.get("tunnel_all_ref") or "") if live else ""      # P5: Tunnel entire system (اکانت/گروه/manual)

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
    auto_refs = [r for r in need if str(r).startswith(GROUP_PREFIX)]
    need = [r for r in need if r not in auto_refs]
    for ref in auto_refs:                                  # اعضای گروه‌ها هم outbound لازم دارن
        g = find_group(data, ref)
        for a in (group_members(data, g) if g else []):
            if a["id"] not in need:
                need.append(a["id"])
    for aid in need:
        a = by_id.get(aid)
        if a is None:
            skipped[aid] = fa_text('Account not found')
            continue
        try:
            if resolve_core(a, bool(xray_exe)) == "xray":
                o, xo = xray_link(session, a)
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
    for ref in auto_refs:
        g = find_group(data, ref)
        members = [tags[i] for i in (group_pool(data, g) if group_mode(g) == "failover" else [a["id"] for a in group_members(data, g)])
                   if i in tags] if g else []
        if not members:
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
    if live and opts.get("lockdown"):
        dead = [ap for ap in apps if ap.get("account") not in (None, "", "off") and ap.get("account") not in tags]
        if dead:
            lock_extra = dead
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
    rules = [{"action": "sniff"}, {"protocol": "dns", "action": "hijack-dns"},
             {"inbound": ["mixed-in"], "outbound": "proxy-select"}]
    inst = sorted([x for x in (opts.get("inst_apps") or []) if live and x.get("port") and x.get("account")],
                  key=lambda x: str(x["id"]))
    for x in inst:      # U19: هر پورت اختصاصی دقیقا به اکانت خودش (اگر قابل استفاده نباشد reject، نه direct)
        t = tags.get(x["account"])
        rules.append({"inbound": [f"inst-{x['id']}"], **({"outbound": t} if t else {"action": "reject"})})
        if not t:
            warnings.append(fa_text('Profile {0}: the account cannot be used; its internet stays blocked').format(x['id']))
    if live:
        if xray_exe:          # فاز XR: جلوگیری از حلقه؛ قبل از Block/قفل/Tunnel entire system
            rules.insert(2, {"process_path_regex": [exe_to_regex(xray_exe)], "outbound": "direct"})
        rules.append({"rule_set": ["apps-always-free"], "outbound": "direct"})           # X3: اول از همه؛ روی Block/قفل/گروه/dir-cover/Tunnel-all غلبه می‌کند
        rules.append({"rule_set": ["apps-block"], "action": "reject"})                    # Offline mode (9C.8)
        public = [{"ip_is_private": True, "invert": True}, {"domain_suffix": LOCAL_DNS_SUFFIXES, "invert": True}]

        def strict_rule(name, **action):
            return {"type": "logical", "mode": "and", "rules": [{"rule_set": [name]}] + public, **action}
        rules.append(strict_rule("apps-locked", action="reject"))
        if all_ref and free_pats:
            rules.append({"rule_set": ["apps-free"], "outbound": "direct"})               # P5: Free = direct صریح
        for key, tag in used:       # 9A.1: قبل از همه‌ی استثناها و قانون‌های direct
            if opts.get("tun_udp") is False:
                rules.append({"network": "udp", "rule_set": [f"apps-{key}-st"], "action": "reject"})
            rules.append(strict_rule(f"apps-{key}-st", outbound=tag))
        for tag, _c in extras:                                                           # استثناهای هر برنامه -> direct
            rules.append({"rule_set": [tag], "outbound": "direct"})
        known_rs = {rs.get("tag") for rs in routing.get("rule_sets") or [] if rs.get("tag") and rs.get("url")}
        for r in routing.get("rules") or []:                                             # قانون‌های دلخواه روی ترافیک برنامه‌های تونل‌شده (به ترتیب لیست)
            m = _custom_rule_matcher(r)
            act = r.get("action", "proxy")
            if not m or not used:
                continue
            if any(t not in known_rs for t in m.get("rule_set", [])):
                warnings.append(fa_text('A routing rule points to an undefined rule_set and was skipped'))
                continue
            for key, tag in used:                     # (برنامه‌های این اکانت) AND (شرط قانون)
                target = ({"action": "reject"} if act == "block" else
                          {"outbound": "direct" if act == "direct" else tag})
                rules.append({"type": "logical", "mode": "and",
                              "rules": [{"rule_set": [f"apps-{key}", f"apps-{key}-nl"]}, dict(m)], **target})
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
    cfg = {"log": {"level": opts.get("log_level") or "info", "timestamp": True}, "dns": dns, "inbounds": inbounds,
           "outbounds": outbounds, "route": route,
           "experimental": {"clash_api": {"external_controller": f"127.0.0.1:{int(session['clash_port'])}",
                                          "secret": session["secret"]}}}
    if endpoints:
        cfg["endpoints"] = endpoints
    xcfg = build_xray_config(xlinks, "warning" if live else "info") if xlinks else None
    return cfg, {"warnings": warnings, "tags": tags, "skipped": skipped, "rulesets": rulesets, "xray": xcfg,
                 "xray_ids": [xo["tag"][len("acct-"):] for _so, xo in xlinks]}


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


