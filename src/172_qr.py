# ---------------------------------------------------------------------------
# QR1: کیوآر اکانت (خواندن از عکس/کلیپ‌بورد/صفحه و ساخت برای گوشی)
# zxing-cpp = خواندن، segno = ساخت؛ نبودن هر کدام فقط همان کار را غیرفعال می‌کند.
# متن خوانده‌شده محرمانه است و هرگز لاگ نمی‌شود (R6).
# ---------------------------------------------------------------------------
def qr_reader():
    try:
        import zxingcpp
        return zxingcpp
    except ImportError:
        return None


def qr_maker():
    try:
        import segno
        return segno
    except ImportError:
        return None


def qr_decode(w, h, bgra):
    """BGRA از بالا به پایین -> لیست متن کیوآرها (بدون تکرار). کتابخانه نباشد -> None."""
    zx = qr_reader()
    if zx is None:
        return None
    buf = bytearray(bgra)                     # ImageView بافر را نگه نمی‌دارد؛ باید تا پایان خواندن زنده بماند
    view = zx.ImageView(memoryview(buf), w, h, zx.ImageFormat.BGRA)
    found = zx.read_barcodes(view, formats=zx.BarcodeFormat.QRCode, text_mode=zx.TextMode.Plain)
    out = []
    for r in found:
        text = (r.text or "").strip()
        if text and text not in out:
            out.append(text)
    return out


def qr_on_white(bgra):
    """پیکسل‌های شفاف سفید شوند (کیوآر با زمینه‌ی شفاف وگرنه یک‌دست سیاه دیده می‌شود)."""
    alpha = bytes(bgra[3::4])
    if alpha.count(255) == len(alpha):
        return bgra
    out = bytearray(bgra)
    for i, a in enumerate(alpha):
        if a < 128:
            out[i * 4:i * 4 + 4] = b"\xff\xff\xff\xff"
    return bytes(out)


def qr_load_image(path):
    """عکس PNG/JPG/BMP/GIF -> (w, h, bgra) با GDI+ ویندوز؛ نشد -> None."""
    if not IS_WIN:
        return None
    import ctypes
    gp = ctypes.WinDLL("gdiplus")

    class Startup(ctypes.Structure):
        _fields_ = [("version", ctypes.c_uint32), ("callback", ctypes.c_void_p),
                    ("a", ctypes.c_int), ("b", ctypes.c_int)]

    class Data(ctypes.Structure):
        _fields_ = [("width", ctypes.c_uint), ("height", ctypes.c_uint), ("stride", ctypes.c_int),
                    ("format", ctypes.c_int), ("scan0", ctypes.c_void_p), ("reserved", ctypes.c_size_t)]
    token, image = ctypes.c_void_p(), ctypes.c_void_p()
    if gp.GdiplusStartup(ctypes.byref(token), ctypes.byref(Startup(1, None, 0, 0)), None):
        return None
    try:
        if gp.GdipCreateBitmapFromFile(ctypes.c_wchar_p(path), ctypes.byref(image)):
            return None
        try:
            w, h = ctypes.c_uint(), ctypes.c_uint()
            gp.GdipGetImageWidth(image, ctypes.byref(w))
            gp.GdipGetImageHeight(image, ctypes.byref(h))
            if not w.value or not h.value or w.value * h.value > 40_000_000:
                return None
            rect, data = (ctypes.c_int * 4)(0, 0, w.value, h.value), Data()
            # 1 = فقط خواندن، 0x26200A = 32bppARGB
            if gp.GdipBitmapLockBits(image, rect, 1, 0x26200A, ctypes.byref(data)):
                return None
            try:
                rows = b"".join(ctypes.string_at(data.scan0 + y * data.stride, w.value * 4) for y in range(h.value))
            finally:
                gp.GdipBitmapUnlockBits(image, ctypes.byref(data))
            return w.value, h.value, qr_on_white(rows)
        finally:
            gp.GdipDisposeImage(image)
    finally:
        gp.GdiplusShutdown(token)


def qr_ppm(text, target=440, border=4):
    """متن -> (بایت‌های PPM سیاه‌وسفید، ضلع). کتابخانه نباشد -> None؛ متن خیلی بلند -> ValueError."""
    segno = qr_maker()
    if segno is None:
        return None
    matrix = segno.make(text, error="m", micro=False, boost_error=False).matrix
    n = len(matrix)
    scale = max(3, target // (n + 2 * border))
    side = (n + 2 * border) * scale
    dark, light = b"\x00" * (3 * scale), b"\xff" * (3 * scale)
    edge = light * border
    blank = light * (n + 2 * border) * (border * scale)
    body = b"".join((edge + b"".join(dark if v else light for v in row) + edge) * scale for row in matrix)
    return b"P6 %d %d 255\n" % (side, side) + blank + body + blank, side


def qr_is_sub_url(text):
    """آدرس اشتراک (http با مسیر یا پرس‌وجو، بدون user@) در برابر لینک پروکسی HTTP."""
    t = text.strip()
    if "\n" in t or not t.lower().startswith(("http://", "https://")):
        return False
    u = urllib.parse.urlsplit(t)
    return "@" not in u.netloc and bool(u.path.strip("/") or u.query)


FA_UI.setdefault("Show QR code...", "نمایش کیوآر...")
FA_UI.setdefault("QR code from image file...", "کیوآر از فایل عکس...")
FA_UI.setdefault("QR code from clipboard image", "کیوآر از عکس کلیپ‌بورد")
FA_UI.setdefault("QR code from screen", "کیوآر از روی صفحه")
FA_UI.setdefault("QR code", "کیوآر")
FA_UI.setdefault("Images", "عکس‌ها")
FA_UI.setdefault("The QR code tool is not included in this build.", "ابزار کیوآر در این نسخه گذاشته نشده است.")
FA_UI.setdefault("This image could not be opened.", "این عکس باز نشد.")
FA_UI.setdefault("There is no image in the clipboard.", "در کلیپ‌بورد عکسی نیست.")
FA_UI.setdefault("No QR code was found.", "کیوآری پیدا نشد.")
FA_UI.setdefault("Reading the QR code...", "در حال خواندن کیوآر...")
FA_UI.setdefault("Could not read the QR code.", "خواندن کیوآر انجام نشد.")
FA_UI.setdefault("The QR code holds a subscription address. Add it?", "این کیوآر آدرس اشتراک است. اضافه شود؟")
FA_UI.setdefault("No account was found in the QR code.", "در این کیوآر اکانتی نبود.")
FA_UI.setdefault("Import: +{0}, duplicates {1}, errors {2}", "وارد شد: {0}، تکراری: {1}، خطا: {2}")
FA_UI.setdefault("A QR code cannot be made for this account.", "برای این اکانت نمی‌شود کیوآر ساخت.")
FA_UI.setdefault("Select an account in the table first.", "اول یک اکانت را در جدول انتخاب کن.")
FA_UI.setdefault("Scan it with the phone app. Anyone who sees this code can use the account.",
                 "با برنامه‌ی گوشی اسکن کن. هر کس این کد را ببیند می‌تواند از اکانت استفاده کند.")


