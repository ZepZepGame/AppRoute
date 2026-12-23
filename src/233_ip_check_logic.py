# ---------- Y12: «IP این برنامه چیه؟» (منطق خالص؛ بدون tkinter؛ قبل از class App) ----------
# IP کامل هرگز داخل متن نتیجه نمی‌آید (فقط ip_mask)؛ آدرس سرور اکانت به هیچ سرویس بیرونی نمی‌رود:
# تست «probe» فقط از پورت اختصاصی همان برنامه به CF_TRACE (1.1.1.1، از داخل خود اکانت) می‌رود.

def ipchk_eq(a, b):
    """برابری دو IP (IPv6 با شکل‌های مختلف هم یکی حساب می‌شود)؛ خالی/نامعتبر = False."""
    try:
        return bool(a) and bool(b) and ipaddress.ip_address(str(a).strip()) == ipaddress.ip_address(str(b).strip())
    except ValueError:
        return False


def ipchk_probe(port, probe=None):
    """از پورت اختصاصی آیتم (inbound inst-<id>) یک درخواست به CF_TRACE می‌زند (blocking) -> (ip, cc).
    خطا = ValueError با متن کوتاه (بدون IP/آدرس سرور؛ http_probe خودش mask_secret می‌کند)."""
    ok, why, body = (probe or http_probe)(proxy_opener(port), CF_TRACE)
    tr = parse_cf_trace(body) if ok else {}
    ip = str(tr.get("ip", "")).strip()
    if not ok or not ip:
        raise ValueError(str(why or "no answer")[:120])
    return ip, str(tr.get("loc", "")).strip().upper()[:2]


def ipchk_verdict(mode, acct="", exit_ip="", exit_cc="", acct_ip="", real_ip="", real_mask="", leak=0, tunnel=0, why=""):
    """-> (level, متن فارسی یک‌جمله‌ای). level: ok | bad | warn | info.
    mode: direct | idle | core_off | unsupported | probe_fail | no_conns | conns | probe.
    exit_ip = IP دیده‌شده‌ی این برنامه (probe) یا IP ذخیره‌ی اکانت (conns)؛ acct_ip = IP ذخیره‌ی اکانت (Info)؛
    real_ip = IP واقعی کامل (فقط حافظه)، real_mask = ip_mask ذخیره‌شده‌ی IP واقعی. IP کامل در متن نیست."""
    nm = acct or "?"
    m = ip_mask(exit_ip) if exit_ip else ""
    cc = f" ({exit_cc})" if exit_cc else ""
    if mode == "direct":
        return "info", fa_text("Direct (your choice): this program uses your real IP.")
    if mode == "idle":
        return "info", fa_text("Not possible for this program; Start it first (it must be running).")
    if mode == "core_off":
        return "warn", fa_text("Not possible for this program; the tunnel core is off (press Connect or start the core).")
    if mode == "unsupported":
        return "info", fa_text("Not possible for this program; {why}").format(why=why)
    if mode == "probe_fail":
        return "warn", fa_text("The test could not run; {why}").format(why=why)
    if mode == "no_conns":
        return "info", fa_text("This program has no active connection now; make it use the network and try again.")
    same_real = ipchk_eq(exit_ip, real_ip)
    if mode == "conns":
        if leak:
            return "bad", fa_text("Your real IP ✖ leak! {leak} connections of this program went directly (without tunnel).").format(leak=leak)
        if same_real or ipchk_eq(acct_ip, real_ip):
            return "bad", fa_text("Your real IP ✖ leak! Account {nm} does not change your IP.").format(nm=nm)
        extra = fa_text(" Account exit IP: {ip}.").format(ip=m + cc) if m else ""
        return "ok", fa_text("All {tunnel} connections of this program go through account {nm} ✔{extra}").format(tunnel=tunnel, nm=nm, extra=extra)
    # mode == "probe": exit_ip = چیزی که خود این برنامه (از پورت اختصاصی‌اش) می‌بیند
    if same_real:
        return "bad", fa_text("Your real IP ✖ leak! This program's own port does not change your IP.")
    if not real_ip and real_mask and m and real_mask == m:
        return "warn", fa_text("This program's IP: {ip} — same network as your real IP; suspicious (maybe same ISP/CGNAT).").format(ip=m + cc)
    if not real_ip and not real_mask:
        return "warn", fa_text("This program's IP: {ip} — your real IP is unknown, so it cannot be compared.").format(ip=m + cc)
    if acct_ip:
        if ipchk_eq(exit_ip, acct_ip):
            return "ok", fa_text("This program's IP: {ip} — matches account {nm} ✔").format(ip=m + cc, nm=nm)
        return "warn", fa_text("This program's IP: {ip} — differs from the saved IP of account {nm} (the server may have several exits), but it is not your real IP.").format(ip=m + cc, nm=nm)
    return "ok", fa_text("This program's IP: {ip} — not your real IP ✔ (the IP of account {nm} is not saved yet; use Info)").format(ip=m + cc, nm=nm)
