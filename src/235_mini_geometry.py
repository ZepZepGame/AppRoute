MINI_TILE = 36      # px (در DPI=96) ارتفاع یک ردیف کاشی
MINI_PAD = 8        # px (در DPI=96) حاشیه‌ی بالا+پایین
MINI_MAX_ROWS = 2
MINI_VTILE = 64     # px پهنای یک ستون وقتی نوار به چپ/راست چسبیده


def mini_geometry(monitor, work, taskbar_edge, taskbar_rect=None, dpi=96,
                  rows=1, width_mode="full", content_w=0, edge="bottom"):
    """هندسه‌ی نوار Mini (تابع خالص؛ بدون UI).

    monitor/work/taskbar_rect: (left, top, right, bottom) با مختصات مجازی ویندوز
    (مقدار منفی برای مانیتور چپ/بالای اصلی مجاز است).
    work = work area همان مانیتور *پیش از* رزرو جای AppBar.
    taskbar_edge: "bottom" | "top" | "left" | "right" | None (None = نامعلوم/مخفی).
    width_mode: "full" = کل عرض work area ؛ "compact" = فقط content_w (px فیزیکی)
    و چسبیده به انتهای راست (کنار ساعت).
    edge: لبه‌ی چسبیدن نوار (bottom/top/left/right)؛ در چپ/راست content_w طول عمودی است.
    خروجی: dict(x, y, w, h, edge, fallback).
    fallback=True یعنی نوار وظیفه پایین نیست و نوار روی لبه‌ی پایین work area
    نشسته (نه لبه‌ی نوار وظیفه). taskbar_rect فقط برای تشخیص/ثبت است؛ لبه‌ی
    پایین نوار Mini = work.bottom (برابر لبه‌ی بالای نوار وظیفه‌ی پایین).
    """
    try:
        dpi = int(dpi)
    except (TypeError, ValueError):
        dpi = 96
    if dpi < 48:
        dpi = 96
    try:
        rows = int(rows)
    except (TypeError, ValueError):
        rows = 1
    rows = max(1, min(MINI_MAX_ROWS, rows))
    wl, wt, wr, wb = (int(v) for v in work)
    if wr <= wl or wb <= wt:      # work area خراب → monitor
        wl, wt, wr, wb = (int(v) for v in monitor)
    if edge not in ("bottom", "top", "left", "right"):
        edge = "bottom"
    vertical = edge in ("left", "right")
    tile = MINI_VTILE if vertical else MINI_TILE
    thick = int(round((rows * tile + MINI_PAD) * dpi / 96.0))
    thick = max(1, min(thick, (wr - wl) if vertical else (wb - wt)))
    full = (wb - wt) if vertical else (wr - wl)
    if width_mode == "compact" and content_w and content_w > 0:
        length = max(1, min(int(content_w), full))
    else:
        length = full
    if vertical:
        w, h = thick, length
        x = wl if edge == "left" else wr - w
        y = wb - h
    else:
        w, h = length, thick
        x = wr - w
        y = wt if edge == "top" else wb - h
    fallback = edge == "bottom" and taskbar_edge not in ("bottom", None)
    return {"x": x, "y": y, "w": w, "h": h, "edge": edge,
            "fallback": fallback}
