# ---------------------------------------------------------------------------
# نوار اسکرول خودکار: همه‌ی ttk.Scrollbarها (grid یا pack) فقط وقتی محتوا جا نمی‌شود دیده می‌شوند.
# اگر خود برنامه نوار را grid/grid_remove کند (مثلا تعویض نما)، اختیار با برنامه است.
# ---------------------------------------------------------------------------
_SB = {n: getattr(ttk.Scrollbar, n) for n in ("set", "grid", "grid_remove", "grid_forget", "pack", "pack_forget")}


def _sb_show(sb):
    state, sb._auto = getattr(sb, "_auto", None), None
    if not state:
        return
    if state[0] == "grid":
        _SB["grid"](sb)
        return
    info, after = state[1], state[2]                      # pack: همان جای قبلی در ترتیب چیدمان
    nxt = next((w for w in after if w.winfo_exists() and w.winfo_manager() == "pack"), None)
    if nxt is not None:
        info = dict(info, before=nxt)
    _SB["pack"](sb, **info)


def _sb_hide(sb):
    mgr = sb.winfo_manager()
    if mgr == "grid":
        sb._auto = ("grid",)
        _SB["grid_remove"](sb)
    elif mgr == "pack":
        info = sb.pack_info()
        slaves = info["in"].pack_slaves()
        names = [str(w) for w in slaves]
        sb._auto = ("pack", info, slaves[names.index(str(sb)) + 1:])
        _SB["pack_forget"](sb)


def _sb_apply(sb, first, last):
    need = float(first) > 0.0 or float(last) < 1.0
    hidden = getattr(sb, "_auto", None)
    if need == (not hidden):                              # همین حالا درست است
        return
    now = time.monotonic()                                # متن چندخطی ممکن است بین دو حالت نوسان کند: آن‌وقت دیده بماند
    flips = [t for t in getattr(sb, "_flips", ()) if now - t < 0.5]
    if not need and len(flips) >= 4:
        return
    sb._flips = flips + [now]
    if need:
        _sb_show(sb)
    else:
        _sb_hide(sb)


def _sb_set(sb, first, last):
    _SB["set"](sb, first, last)
    try:
        _sb_apply(sb, first, last)
    except (tk.TclError, ValueError, KeyError):
        pass


def _sb_recheck(sb):
    try:
        if sb.winfo_exists():
            _sb_apply(sb, *sb.get()[:2])
    except (tk.TclError, ValueError, KeyError):
        pass


def _sb_managed(name, shows):
    def call(sb, *args, **kw):
        sb._auto = None
        result = _SB[name](sb, *args, **kw)
        if shows:                                         # برنامه نشانش داد: اگر لازم نیست دوباره پنهان شود
            sb.after_idle(_sb_recheck, sb)
        return result
    return call


ttk.Scrollbar.set = _sb_set
for _n in ("grid", "pack"):
    setattr(ttk.Scrollbar, _n, _sb_managed(_n, True))
for _n in ("grid_remove", "grid_forget", "pack_forget"):
    setattr(ttk.Scrollbar, _n, _sb_managed(_n, False))
