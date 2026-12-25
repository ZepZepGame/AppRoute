# ---------------------------------------------------------------------------
# NA5: تصویر کلیپ‌بورد (CF_DIB) -> (w, h, BGRA از بالا به پایین)
# ---------------------------------------------------------------------------
def dib_to_bgra(data):
    """فقط 24/32 بیتی بدون فشرده‌سازی؛ غیر از آن None. تابع خالص."""
    import struct
    if len(data) < 40:
        return None
    hsize, w, h, _planes, bpp, comp = struct.unpack_from("<IiiHHI", data, 0)
    used = struct.unpack_from("<I", data, 32)[0]
    if bpp not in (24, 32) or comp not in (0, 3) or w <= 0 or h == 0 or w * abs(h) > 40_000_000:
        return None
    off = hsize + (12 if comp == 3 and hsize == 40 else 0) + used * 4
    step = bpp // 8
    stride = (w * step + 3) // 4 * 4
    rows = abs(h)
    if len(data) < off + stride * rows:
        return None
    out = bytearray(w * rows * 4)
    for y in range(rows):
        src = off + stride * (rows - 1 - y if h > 0 else y)
        line = data[src:src + w * step]
        dst = y * w * 4
        for c in range(3):
            out[dst + c:dst + w * 4:4] = line[c::step]
        out[dst + 3:dst + w * 4:4] = b"\xff" * w
    return w, rows, bytes(out)


def clipboard_image():
    """تصویر کلیپ‌بورد ویندوز یا None."""
    import ctypes
    u32, k32 = ctypes.WinDLL("user32"), ctypes.WinDLL("kernel32")
    u32.OpenClipboard.argtypes = [ctypes.c_void_p]
    u32.GetClipboardData.argtypes = [ctypes.c_uint]
    u32.GetClipboardData.restype = ctypes.c_void_p
    k32.GlobalLock.argtypes = k32.GlobalUnlock.argtypes = k32.GlobalSize.argtypes = [ctypes.c_void_p]
    k32.GlobalLock.restype = ctypes.c_void_p
    k32.GlobalSize.restype = ctypes.c_size_t
    if not u32.IsClipboardFormatAvailable(8) or not u32.OpenClipboard(None):
        return None
    try:
        h = u32.GetClipboardData(8)
        ptr = k32.GlobalLock(h) if h else None
        if not ptr:
            return None
        try:
            data = ctypes.string_at(ptr, k32.GlobalSize(h))
        finally:
            k32.GlobalUnlock(h)
    finally:
        u32.CloseClipboard()
    return dib_to_bgra(data)


