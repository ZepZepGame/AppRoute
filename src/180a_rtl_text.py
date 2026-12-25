# ---------- راست‌به‌چپ متن فارسی در کادرهای tk.Text (چت تب AI، پنل AI، تاریخچه، Mini) ----------
# Text ویندوز جهت پایه را چپ‌به‌راست می‌گیرد و جمله‌ی فارسی به‌هم‌ریخته دیده می‌شود. هر سطر نمایشی با RLE...PDF
# پیچیده و راست‌چین می‌شود؛ چون Tk سطر شکسته‌شده را تکه‌تکه می‌کشد، شکستن سطر همین‌جا انجام می‌شود.
RTL_RLE, RTL_PDF = "\u202b", "\u202c"


def has_rtl(text):
    import unicodedata
    return any(unicodedata.bidirectional(ch) in ("R", "AL") for ch in str(text))


def bidi_strip(text):
    """حذف نشانه‌های جهت (برای کپی)."""
    return str(text).replace(RTL_RLE, "").replace(RTL_PDF, "")


def rtl_layout(text, measure, width):
    """-> [(سطر، راست‌به‌چپ؟، کد؟)]. سطر فارسی از نشانه‌های markdown پاک و به عرض width شکسته می‌شود؛
    سطر بدون حرف فارسی و بلوک کد دست نمی‌خورد."""
    out, code = [], False
    for line in str(text).split("\n"):
        if line.lstrip().startswith("```"):
            code = not code
            continue
        if code or not has_rtl(line):
            out.append((line, False, code))
            continue
        s = line.strip().replace("**", "").replace("`", "")
        if s.startswith("#"):
            s = s.lstrip("#").strip()
        elif s[:2] in ("- ", "* "):
            s = "\u2022 " + s[2:]
        cur = ""
        for word in s.split():
            trial = word if not cur else cur + " " + word
            if cur and measure(trial) > width:
                out.append((RTL_RLE + cur + RTL_PDF, True, False))
                cur = word
            else:
                cur = trial
        out.append((RTL_RLE + cur + RTL_PDF, True, False))
    return out


def rtl_insert(widget, text, tags=()):
    """متن را در Text می‌نویسد (ته آن؛ هر سطر با خط تازه). کادر باید تگ‌های rtl و code داشته باشد."""
    import tkinter.font as tkfont
    font = tkfont.Font(widget, font=widget.cget("font"))
    pad = 2 * int(str(widget.cget("padx"))) + 24
    width = widget.winfo_width() - pad
    if width < 80:
        width = 360
    if "ask" in tags:
        width = int(width * 0.88)                       # سطر پررنگ پهن‌تر است
    for line, rtl, code in rtl_layout(text, font.measure, width):
        extra = ("rtl",) if rtl else ("code",) if code else ()
        widget.insert("end", line + "\n", tuple(tags) + extra)


def rtl_bind(widget, rerender):
    """با تغییر عرض دوباره چیده می‌شود؛ کپی انتخاب‌شده بدون نشانه‌ی جهت."""
    state = {"w": 0, "job": None}

    def later():
        state["job"] = None
        if widget.winfo_exists():
            rerender()

    def configure(e):
        if abs(e.width - state["w"]) < 12:
            return
        state["w"] = e.width
        if state["job"]:
            widget.after_cancel(state["job"])
        state["job"] = widget.after(120, later)

    def copy(_e=None):
        try:
            text = widget.get("sel.first", "sel.last")
        except tk.TclError:
            return "break"
        widget.clipboard_clear()
        widget.clipboard_append(bidi_strip(text))
        return "break"

    widget.bind("<Configure>", configure, add="+")
    widget.bind("<<Copy>>", copy)


def rtl_entry_bind(widget):
    """کادر نوشتن چندخطی: وقتی متن فارسی است راست‌چین می‌شود."""
    widget.tag_configure("rtl", justify="right")

    def sync(_e=None):
        widget.tag_remove("rtl", "1.0", "end")
        if has_rtl(widget.get("1.0", "end-1c")):
            widget.tag_add("rtl", "1.0", "end")

    for ev in ("<KeyRelease>", "<<Paste>>"):
        widget.bind(ev, lambda e: widget.after_idle(sync), add="+")
