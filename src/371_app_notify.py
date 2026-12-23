    # ---------- Y14: صف مرکزی نوتیف (flash در 320 از اینجا رد می‌شود؛ بعد از 369 در parts.txt) ----------
    # قواعد: safety/error هرگز سرکوب یا ادغام نمی‌شوند (نشت، Kill-switch، Lockdown)؛ notice (پیش‌فرض flash) فقط با key ادغام می‌شود؛
    # info فقط اگر settings[notify_info] روشن باشد (پیش‌فرض روشن = رفتار قبلی) و عین‌پیام تکراری در 10 ثانیه نشان داده نمی‌شود؛
    # پیام ادغام‌شده/سرکوب‌شده در self.log ثبت می‌شود (R6: mask_secret)؛ پیام نمایش‌داده‌شده را خود فراخواننده لاگ می‌کرد.
    NOTIFY_MERGE_SEC = 1.5
    NOTIFY_DEDUPE_SEC = 10.0
    NOTIFY_LEVELS = ("info", "notice", "warn", "error", "safety")

    def notify_gate(self, msg, level="notice", key=None, many=None):
        """-> متنی که باید نشان داده شود، یا None (نشان نده). هرگز exception نمی‌دهد."""
        text = str(msg)
        try:
            now = time.time()
            level = level if level in self.NOTIFY_LEVELS else "notice"
            if level in ("safety", "error"):
                return text
            st = self.__dict__.setdefault("_notify_state", {"keys": {}, "seen": {}})
            if level == "info":
                if not self.settings.get("notify_info", True):
                    self.log(f"notify[off]: {mask_secret(text)[:160]}")
                    return None
                last = st["seen"].get(text)
                if last is not None and now - last <= self.NOTIFY_DEDUPE_SEC:
                    st["seen"][text] = now
                    self.log(f"notify[repeat]: {mask_secret(text)[:160]}")
                    return None
                st["seen"][text] = now
                if len(st["seen"]) > 200:
                    st["seen"] = {t: ts for t, ts in st["seen"].items() if now - ts <= self.NOTIFY_DEDUPE_SEC}
            if key:
                k = st["keys"].get(key)
                if k and now - k["ts"] <= self.NOTIFY_MERGE_SEC:
                    k["n"] += 1
                    k["ts"] = now
                    fmt = many or k["many"]
                    out = fmt.format(n=k["n"]) if fmt else f"{k['text']} (×{k['n']})"
                    self.log(f"notify[merged x{k['n']}]: {mask_secret(text)[:160]}")
                    return out
                st["keys"][key] = {"ts": now, "n": 1, "text": text, "many": many}
                if len(st["keys"]) > 100:
                    st["keys"] = {a: b for a, b in st["keys"].items() if now - b["ts"] <= self.NOTIFY_MERGE_SEC}
            return text
        except Exception:
            return text
