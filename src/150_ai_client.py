# ---------------------------------------------------------------------------
# فاز 8: دستیار AI (تنظیمات sm_data\ai.json، کلاینت استریم، ساخت prompt). توابع این بخش بدون UI هستن.
# ---------------------------------------------------------------------------
AI_KINDS = ("openai", "anthropic")
AI_BASE = {"openai": "https://api.openai.com/v1", "anthropic": "https://api.anthropic.com/v1"}
AI_PRESETS = (("router", "Default router", "openai", ""), ("lmstudio", "LM Studio (local)", "openai", "http://localhost:1234/v1"),
              ("openai", "OpenAI", "openai", AI_BASE["openai"]), ("anthropic", "Anthropic", "anthropic", AI_BASE["anthropic"]))
# 9A.4: سؤال آماده برای تصویر (فقط وقتی عکس انتخاب شده توی منوی پنل میاد؛ از Questions قابل ویرایش/حذفه)
AI_OCR_QUESTION = {"id": "q_ocr", "name": "متن تایپ‌شده‌ی تصویر", "text": "متن تایپ‌شده‌ی همین تصویر را می‌خواهم",
                   "image_only": True, "ctrl": False, "alt": False, "shift": False, "button": -1}
AI_QUESTIONS = ({"id": "q1", "name": "توضیح روان", "text": "این نوشته را به فارسی روان برایم توضیح بده: ()",
                 "ctrl": True, "alt": False, "shift": False, "button": 2},
                {"id": "q2", "name": "ترجمه", "text": "این نوشته را به فارسی ترجمه کن: ()",
                 "ctrl": False, "alt": False, "shift": False, "button": -1},
                AI_OCR_QUESTION)
AI_MENU = {"ctrl": False, "alt": True, "shift": False, "button": 0}

# V11: پروفایل پیش‌فرض (id=router، builtin=True) به روتر خود برنامه‌نویس وصل است؛ آدرس/کلید فقط اینجا (مبهم‌شده) هست،
# هرگز توی ai.json / لاگ / Export / Backup / UI نوشته یا نشان داده نمی‌شود (R6). فقط مبهم‌سازی است نه رمزنگاری.
_AI_SALT = b"ShortcutManager.AIDefault.v1"
_AI_BUILTIN_BASE = "2zIz3fc4h+N7NDOeIZ2C09hbMsccGSEVBIK60yHu"
_AI_BUILTIN_KEY = "rnPdsCt1NMFzws7Cjxl3kVcGPwhYyP6RYbEPo90hKJz4d93nJ3FlkXPCmsCPGXWYQxFrTkueuIo+9Q=="


def _ai_unmask(blob):
    import hashlib
    ks = hashlib.sha256(_AI_SALT).digest()
    raw = base64.b64decode(blob)[::-1]
    return bytes(b ^ ks[i % len(ks)] for i, b in enumerate(raw)).decode("utf-8")


def ai_builtin_secrets():
    """-> (base_url, api_key) پیش‌فرض داخلی."""
    return _ai_unmask(_AI_BUILTIN_BASE), _ai_unmask(_AI_BUILTIN_KEY)


def ai_is_builtin(profile):
    return bool(profile.get("builtin"))


def ai_key_of(profile):
    """کلید خام یک پروفایل: داخلی یا از ai.json (DPAPI)."""
    if ai_is_builtin(profile):
        return ai_builtin_secrets()[1]
    return unprotect_secret(profile.get("api_key", ""))


def ai_reset_default(d):
    """V11 Reset to default: پروفایل router دوباره روی روتر داخلی (کلید/آدرس شخصی پاک)."""
    for p in d.get("profiles", []):
        if p.get("id") == "router":
            p.update({"name": "Default router", "kind": "openai", "base_url": "", "api_key": "", "builtin": True})
            return p
    p = {"id": "router", "name": "Default router", "kind": "openai", "base_url": "", "api_key": "", "model": "",
         "via": "direct", "builtin": True}
    d.setdefault("profiles", []).insert(0, p)
    return p


def _dpapi(data, protect):
    import ctypes
    from ctypes import wintypes

    class Blob(ctypes.Structure):
        _fields_ = [("cb", wintypes.DWORD), ("pb", ctypes.c_void_p)]
    crypt32 = ctypes.WinDLL("crypt32", use_last_error=True)
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel32.LocalFree.argtypes = [ctypes.c_void_p]
    kernel32.LocalFree.restype = ctypes.c_void_p
    buf = ctypes.create_string_buffer(data, len(data))
    src, dst = Blob(len(data), ctypes.cast(buf, ctypes.c_void_p)), Blob()
    fn = crypt32.CryptProtectData if protect else crypt32.CryptUnprotectData
    fn.argtypes = [ctypes.POINTER(Blob), ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p,
                   wintypes.DWORD, ctypes.POINTER(Blob)]
    fn.restype = wintypes.BOOL
    if not fn(ctypes.byref(src), None, None, None, None, 1, ctypes.byref(dst)):      # 1 = UI_FORBIDDEN
        raise OSError(f"DPAPI error {ctypes.get_last_error()}")
    try:
        return ctypes.string_at(dst.pb, dst.cb)
    finally:
        kernel32.LocalFree(dst.pb)


def protect_secret(text):
    """روی ویندوز DPAPI (خطا = OSError؛ هیچ‌وقت بی‌صدا خام ذخیره نمی‌شه). خارج ویندوز (فقط تست) base64."""
    if not text:
        return ""
    raw = text.encode("utf-8")
    if IS_WIN:
        return "dpapi:" + base64.b64encode(_dpapi(raw, True)).decode("ascii")
    return "b64:" + base64.b64encode(raw).decode("ascii")


def unprotect_secret(stored):
    try:
        kind, _, body = str(stored or "").partition(":")
        raw = base64.b64decode(body)
        if kind == "dpapi" and IS_WIN:
            return _dpapi(raw, False).decode("utf-8")
        return raw.decode("utf-8") if kind == "b64" else ""
    except (OSError, ValueError):
        return ""


def ai_normalize(raw):
    """محتوای ai.json -> dict کامل و سالم."""
    d = dict(raw) if isinstance(raw, dict) else {}
    profs = []
    for p in d.get("profiles") if isinstance(d.get("profiles"), list) else []:
        if isinstance(p, dict) and p.get("id"):
            profs.append({"id": str(p["id"]), "name": str(p.get("name") or p["id"]),
                          "kind": p.get("kind") if p.get("kind") in AI_KINDS else "openai",
                          "base_url": str(p.get("base_url") or ""), "api_key": str(p.get("api_key") or ""),
                          "model": str(p.get("model") or ""), "via": str(p.get("via") or "direct")})
            if p.get("builtin") or (p["id"] == "router" and not profs[-1]["base_url"] and not profs[-1]["api_key"]):
                profs[-1].update({"builtin": True, "base_url": "", "api_key": "", "kind": "openai"})      # V11: هرگز آدرس/کلید داخلی توی فایل نیست
                if profs[-1]["name"] in ("My AI router", "router"):
                    profs[-1]["name"] = "Default router"
    if not profs:
        profs = [{"id": i, "name": n, "kind": k, "base_url": u, "api_key": "", "model": "", "via": "direct",
                  **({"builtin": True} if i == "router" else {})} for i, n, k, u in AI_PRESETS]
    d["profiles"] = profs
    if d.get("active") not in [p["id"] for p in profs]:
        d["active"] = profs[0]["id"]
    for key, default in (("questions", [dict(q) for q in AI_QUESTIONS]), ("menu", dict(AI_MENU)), ("panel_size", None),
                         ("profile", {"fields": {}, "custom": []}), ("history_limit", 200), ("excluded_apps", []),
                         ("private", False), ("hooks_enabled", True)):
        if key not in d or (default is not None and not isinstance(d[key], type(default))):
            d[key] = default
    if not d.get("ocr_seeded"):       # یک بار به ai.json قدیمی اضافه می‌شه؛ اگه کاربر حذفش کرد برنمی‌گرده
        if not any(isinstance(q, dict) and q.get("id") == "q_ocr" for q in d["questions"]):
            d["questions"].append(dict(AI_OCR_QUESTION))
        d["ocr_seeded"] = True
    d["version"] = 1
    return ai_localize(d)


def build_prompt(question, text="", image=None):
    """مثل background.js: متن جای () می‌شینه؛ اگه () نبود ته سؤال اضافه می‌شه."""
    if image:
        return question.replace("()", fa_text('(attached image)'), 1)
    quoted = f'"""\n{text}\n"""'
    return question.replace("()", f"\n{quoted}\n", 1) if "()" in question else f"{question}\n\n{quoted}"


class AIError(Exception):
    pass


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a, **k):      # کلید نباید دنبال redirect به سرور دیگه بره
        return None


def ai_base_url(profile):
    if ai_is_builtin(profile):
        return ai_builtin_secrets()[0].rstrip("/")
    return (profile.get("base_url") or "").strip().rstrip("/") or ("" if profile.get("id") == "router" else AI_BASE[profile["kind"]])


def ai_is_local(url):
    host = (urllib.parse.urlsplit(url).hostname or "").lower()
    return host in ("localhost", "::1") or host.startswith("127.")


def ai_headers(profile, key, url):
    base = ai_base_url(profile)
    if not key and any(base.startswith(u) for u in AI_BASE.values()):
        raise AIError(fa_text('API key is empty. Enter it in the AI tab first.'))
    if urllib.parse.urlsplit(url).scheme not in ("http", "https"):
        raise AIError(fa_text('Base URL must start with http:// or https://.'))
    h = {"Content-Type": "application/json", "User-Agent": "AppRoute/" + APP_VERSION}
    if profile["kind"] == "anthropic":
        h["anthropic-version"] = "2023-06-01"
        if key:
            h["x-api-key"] = key
    elif key:
        h["Authorization"] = "Bearer " + key
    return h


def ai_build_request(profile, key, messages, stream=True):
    """messages = [{role, text, image?(data URL)}] -> (url, headers, body)."""
    anthropic = profile["kind"] == "anthropic"
    base = ai_base_url(profile)
    if not base:
        raise AIError(fa_text('Base URL is empty. Enter the service address in the AI tab.'))
    url = base + ("/messages" if anthropic else "/chat/completions")

    def content(m):
        if not m.get("image"):
            return m["text"]
        parts = [{"type": "text", "text": m["text"]}]
        urls = m["image"] if isinstance(m["image"], (list, tuple)) else [m["image"]]      # NA3: چند تصویر
        for url_data in urls:
            head, _, data = url_data.partition(",")
            parts.append({"type": "image", "source": {"type": "base64", "media_type": head[5:].split(";")[0] or "image/jpeg",
                                                       "data": data}} if anthropic else
                         {"type": "image_url", "image_url": {"url": url_data}})
        return parts
    body = {"messages": [{"role": m["role"], "content": content(m)} for m in messages]}
    if stream:
        body["stream"] = True
    if profile.get("model"):
        body["model"] = profile["model"]           # خالی = انتخاب با سرویس
    if anthropic:
        body["max_tokens"] = 4000
    return url, ai_headers(profile, key, url), body


def _ai_open(url, headers, body, proxy_url, timeout):
    handlers = [_NoRedirect()]
    if ai_is_local(url):
        handlers.append(urllib.request.ProxyHandler({}))          # لوکال هیچ‌وقت از تونل/پروکسی نره
    elif proxy_url:
        handlers.append(urllib.request.ProxyHandler({"http": proxy_url, "https": proxy_url}))
    req = urllib.request.Request(url, data=None if body is None else json.dumps(body).encode("utf-8"), headers=headers)
    return urllib.request.build_opener(*handlers).open(req, timeout=timeout)


def ai_chat(profile, key, messages, on_delta=None, cancel=None, proxy_url=None, timeout=None):
    """blocking (توی thread صدا بزن). -> متن جواب. خطا = AIError با پیام فارسی. timeout = بی‌فعالیتی."""
    url, headers, body = ai_build_request(profile, key, messages)
    timeout = timeout or (300 if ai_is_local(url) else 90)

    def clean(s):
        s = str(s).replace(key, "***") if key else str(s)
        if ai_is_builtin(profile):               # V11: آدرس روتر داخلی هم توی پیام خطا نیاید
            host = (urllib.parse.urlsplit(ai_base_url(profile)).hostname or "")
            s = s.replace(ai_base_url(profile), "***").replace(host, "***") if host else s
        return s
    try:
        try:
            res = _ai_open(url, headers, body, proxy_url, timeout)
        except urllib.error.HTTPError as e:
            err = e.read(2000).decode("utf-8", "replace")
            if e.code != 400 or "stream" not in err.lower():
                raise AIError(fa_text('Service error ({0}): {1}').format(e.code, clean(err)[:300]))
            body.pop("stream")
            res = _ai_open(url, headers, body, proxy_url, timeout)
        anthropic, parts = profile["kind"] == "anthropic", []
        with res:
            if "text/event-stream" in (res.headers.get("Content-Type") or ""):
                for raw in iter(res.readline, b""):
                    if cancel is not None and cancel.is_set():
                        raise AIError(fa_text('Cancelled.'))
                    line = raw.decode("utf-8", "replace").strip()
                    data = line[5:].strip() if line.startswith("data:") else ""
                    if not data or data == "[DONE]":
                        continue
                    j = json.loads(data)
                    if j.get("error"):
                        raise AIError(clean(j["error"].get("message") or fa_text('Service error')))
                    delta = ((j.get("delta") or {}).get("text") if anthropic else
                             ((j.get("choices") or [{}])[0].get("delta") or {}).get("content"))
                    if delta:
                        parts.append(delta)
                        if on_delta:
                            on_delta(delta)
            else:
                j = json.loads(res.read(8000000).decode("utf-8", "replace"))
                parts = ([b.get("text", "") for b in j.get("content") or [] if b.get("type") == "text"] if anthropic else
                         [((j.get("choices") or [{}])[0].get("message") or {}).get("content") or ""])
    except urllib.error.HTTPError as e:
        raise AIError(fa_text('Service error ({0}): {1}').format(e.code, clean(e.read(300).decode('utf-8', 'replace'))))
    except socket.timeout:
        raise AIError(fa_text('The service took too long to respond.'))
    except (urllib.error.URLError, OSError) as e:
        hint = fa_text(' (is LM Studio / the local server running?)') if ai_is_local(url) else ""
        raise AIError(fa_text('Could not connect to the service{0}: {1}').format(hint, clean(e)))
    except (ValueError, AttributeError, TypeError, IndexError):
        raise AIError(fa_text('The service response could not be read.'))
    answer = "".join(parts)
    if not answer:
        raise AIError(fa_text('The service returned an empty response.'))
    return answer


def ai_list_models(profile, key, proxy_url=None):
    base = ai_base_url(profile)
    if not base:
        raise AIError(fa_text('Base URL is empty.'))
    url = base + "/models"
    try:
        with _ai_open(url, ai_headers(profile, key, url), None, proxy_url, 20) as r:
            j = json.loads(r.read(4000000).decode("utf-8", "replace"))
        return sorted(str(m["id"]) for m in j["data"])
    except (urllib.error.URLError, OSError, ValueError, KeyError, TypeError) as e:
        msg = str(e).replace(key, '***') if key else str(e)
        if ai_is_builtin(profile):
            msg = msg.replace(base, '***').replace(urllib.parse.urlsplit(base).hostname or base, '***')
        raise AIError(fa_text('Could not get the model list: {0}').format(msg))


