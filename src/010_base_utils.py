"""
AppRoute (GUI - بدون CMD)
اجرا: دابل‌کلیک روی shortcut_manager.pyw

- شورتکات (.lnk) یا برنامه (.exe ...) رو بکش بنداز تو پنجره -> با اسم اصلی خودش اضافه می‌شه
  (یا راست‌کلیک روی جای خالی جدول > Add... / Import...)
- ادیت: راست‌کلیک روی ردیف > Edit...  (یا F2)
  توی پنجره‌ی Edit: Name / Target / Start in / Process / Notes / Cooldown length / Proxy / تایمرهای دستی
  (Ctrl+A / C / V / X / Z / Y و راست‌کلیک، با هر زبان کیبورد کار می‌کنه)
- رنگ‌ها:  سبز = در حال اجرا | قرمز = کول‌داون | زرد = کمتر از 2 دقیقه به پایان کول‌داون | سفید = نامشخص
- Start / Kill: برنامه‌هایی که با این مدیر اجرا بشن با درخت پروسه‌شون (PID) به همون ردیف وصل می‌شن؛ بیرونی‌ها از روی
  مسیر exe شناسایی می‌شن و اگه چند ردیف یه exe دارن، از روی آرگومان‌های Target (command line) تفکیک می‌شن
- Running for / Cooldown left: کلیک روی سلول، یا راست‌کلیک > Set running time / Set cooldown left، یا توی Edit
- ردیف‌ها رو با درگ‌دراپ (یا Alt+Up / Alt+Down) جابه‌جا کن
- View > Layout (یا Ctrl+Shift+1,2,3؛ پیش‌فرض آیکون‌ها): جدول / جدول با آیکون / آیکون‌ها؛ Ctrl+چرخ موس = اندازه‌ی آیکون
  نوار قرمز کف آیکون = کول‌داون باقی‌مانده (زرد = رو به پایان)، نقطه‌ی سبز = Running، نقطه‌ی آبی = تونل؛ آیکون دلخواه از Edit
- جدول: کلیک روی Running for / Cooldown = شروع تایمر، کلیک دوم = ادیت | کلیک روی Target / Start in = کپی
  دابل‌کلیک روی Name = اگه Running بود بیار بالا (مینیمایز هم باشه) وگرنه اجرا کن | دابل‌کلیک روی Notes = ادیت
- منوی View (یا راست‌کلیک روی هدر جدول): مخفی/نمایش ستون‌ها
- راست‌کلیک > Tunnel / منوی Proxy: هر برنامه از یه اکانت تونل (یا Manual proxy) رد می‌شه. موتور پیش‌فرض داخلی (sing-box + TUN،
  بدون نرم‌افزار جانبی): کل ترافیک TCP/UDP/DNS فقط همون برنامه از تونل می‌ره و بقیه‌ی سیستم مستقیم می‌مونه؛ لوکال/LAN آزاده.
  موتور قدیمی (env + فایروال) هم هست. Tools > Verify tunnel نشت رو چک می‌کنه
- وضعیت کلی (Running / Cooldown / Total / Proxy) توی عنوان پنجره نمایش داده می‌شه | Help > Usage راهنمای کامل
- سه تب بالای برنامه: Programs (همین جدول)، Tunnel (اکانت‌های v2ray/vless/...، سابسکریپشن، تست/سرعت/IP،
  اتصال‌های زنده و لاگ هسته، روتینگ/DNS) و AI (دستیار هوش مصنوعی با میان‌بر موس، پنل شناور، پر کردن فرم). Ctrl+1/2/3 تعویض تب.
- پنجره‌ی باریک هم مشکلی نداره: اسکرول عمودی/افقی کنار جدول و نوار دکمه‌ها خودش می‌شکنه، هیچی بیرون کادر نمی‌مونه.
- لیست و تنظیمات توی shortcuts.json کنار همین فایل ذخیره می‌شن؛ داده‌های تونل/AI توی فولدر sm_data (tunnel.json / ai.json / core)
"""
import atexit
import base64
import calendar
import csv
import ctypes
import hashlib
import io
import json
import os
import re
import ipaddress
import shutil
import socket
import subprocess
import sys
import threading
import time
import uuid
import queue
import sqlite3
import tempfile
import platform
import zipfile
import zlib
import collections
import http.client
import secrets
import urllib.error
import urllib.parse
import urllib.request
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
import tkinter.font

# ---------- CR1: آزادسازی اشیای Tk فقط در نخ اصلی ----------
# GC ممکن است داخل هر نخی اجرا شود؛ __del__ متغیر/عکس/فونت Tk از نخ دیگر منتظر نخ اصلی می‌ماند و اگر نخ اصلی
# همان لحظه داخل Thread.start() باشد، کل برنامه برای همیشه قفل می‌شود.
_TK_DEAD = collections.deque()


def tk_gc_guard(*classes):
    for cls in classes:
        def guarded(self, _orig=cls.__del__):
            if threading.current_thread() is threading.main_thread():
                _orig(self)
            else:
                _TK_DEAD.append((_orig, self))        # نگه داشتن تا نخ اصلی
        cls.__del__ = guarded


def tk_gc_drain():
    """فقط در نخ اصلی کاری می‌کند."""
    if threading.current_thread() is not threading.main_thread():
        return
    while _TK_DEAD:
        orig, obj = _TK_DEAD.popleft()
        try:
            orig(obj)
        except Exception:
            pass


tk_gc_guard(tk.Variable, tk.Image, tkinter.font.Font)

COOLDOWN_HOURS = 5          # پیش‌فرض؛ برای هر برنامه جدا هم قابل تنظیمه
WARN_SEC = 120              # کمتر از این مقدار به پایان کول‌داون -> زرد
GRACE_SEC = 20              # مهلت بعد از Start (قبلا 10)
LAUNCH_WINDOW = 120         # تا این مدت بعد از Start، پروسه‌ی تازه‌ی هم‌exe به همین ردیف وصل می‌شه



def app_dir():
    """پوشه‌ی برنامه؛ در حالت exe (PyInstaller) کنار خود exe (11.2)."""
    return os.path.dirname(os.path.abspath(sys.executable if getattr(sys, "frozen", False) else __file__))


def self_args():
    """آرگومان اجرای دوباره‌ی خودمون؛ exe بسته‌بندی‌شده مسیر اسکریپت نمی‌خواد."""
    return "" if getattr(sys, "frozen", False) else f'"{os.path.abspath(__file__)}"'


DATA_FOLDER_NAME = "AppRoute"             # N8: نام برنامه
OLD_DATA_FOLDER_NAME = "ShortcutManager"  # داده‌ی نام قبلی؛ بار اول کپی می‌شود


def _repath(obj, old, new):
    """مسیرهای مطلقی که داخل sm_data قدیمی را نشان می‌دهند به محل جدید برمی‌گرداند."""
    if isinstance(obj, dict):
        # lock_paths = مسیرهایی که قانون فایروال دارند؛ عوض نشوند تا قانون مسیر جدید هم ساخته شود
        return {k: (v if k == "lock_paths" else _repath(v, old, new)) for k, v in obj.items()}
    if isinstance(obj, list):
        return [_repath(v, old, new) for v in obj]
    if isinstance(obj, str) and old.lower() in obj.lower():
        return re.sub(re.escape(old) + r"(?=$|[\\/\"])", lambda m: new, obj, flags=re.I)
    return obj


def data_root(app, local):
    """N7: -> (پوشه‌ی داده‌ها, پیام). کپی در پوشه‌ی موقت، بعد تغییر نام؛ داده‌ی قدیمی دست نمی‌خورد.
    هر خطا = همان محل قدیمی (کنار برنامه) تا چیزی از دست نرود."""
    if not local:
        return app, ""
    root = os.path.join(local, DATA_FOLDER_NAME)
    stage = root + ".new"

    def has_data(d):
        return os.path.exists(os.path.join(d, "shortcuts.json")) or os.path.isdir(os.path.join(d, "sm_data"))
    try:
        if has_data(root):
            return root, ""
        prev = os.path.join(local, OLD_DATA_FOLDER_NAME)
        if has_data(prev):
            app = prev                                # منبع کپی = پوشه‌ی نام قبلی (دست‌نخورده می‌ماند)
        names = [n for n in ("shortcuts.json", "shortcuts.json.bak", "sm_data")
                 if os.path.exists(os.path.join(app, n))]
        if not names:
            os.makedirs(root, exist_ok=True)
            return root, ""
        shutil.rmtree(stage, ignore_errors=True)
        os.makedirs(stage)
        for n in names:
            src, dst = os.path.join(app, n), os.path.join(stage, n)
            (shutil.copytree if os.path.isdir(src) else shutil.copy2)(src, dst)
        old, new = os.path.join(app, "sm_data"), os.path.join(root, "sm_data")
        for rel in ("shortcuts.json", os.path.join("sm_data", "tunnel.json")):
            p = os.path.join(stage, rel)
            if not os.path.exists(p):
                continue
            try:
                with open(p, encoding="utf-8") as f:
                    d = json.load(f)
            except ValueError:
                continue                          # فایل خراب همان‌طور کپی بماند؛ بازیابی .bak مثل قبل
            with open(p, "w", encoding="utf-8") as f:
                json.dump(_repath(d, old, new), f, ensure_ascii=False, indent=2)
        if os.path.isdir(root):
            os.rmdir(root)                        # فقط اگر خالی باشد
        os.rename(stage, root)
        return root, f"data: copied from {app} to {root}"
    except (OSError, shutil.Error) as e:
        shutil.rmtree(stage, ignore_errors=True)
        return app, f"data: migration failed ({type(e).__name__}); using program folder"


def local_appdata(argv, env):
    """N7: بعد از UAC با حساب ادمین دیگر، LOCALAPPDATA کاربر اصلی از آرگومان --localappdata می‌آید."""
    if "--localappdata" in argv[:-1]:
        p = argv[argv.index("--localappdata") + 1]
        if os.path.isdir(p):
            return p
    return env.get("LOCALAPPDATA")


LOCAL_APPDATA = local_appdata(sys.argv, os.environ) if sys.platform.startswith("win") else None
DATA_ROOT, DATA_NOTE = data_root(app_dir(), LOCAL_APPDATA)
DATA_FILE = os.path.join(DATA_ROOT, "shortcuts.json")
LOG_FILE = os.path.join(DATA_ROOT, "shortcut_manager.log")
ERROR_LOG = os.path.join(DATA_ROOT, "errors.log")      # خطاها
CRASH_LOG = os.path.join(DATA_ROOT, "crash.log")       # کرش‌ها (پایتون و سخت)
_RE_ERRLINE = re.compile(r"(?i)error|failed|exception|traceback|did not exit cleanly|\[FAIL\]|^conn: bad")
_ROUTINE_FAILS = ("delay test failed", "speed test failed", "info test failed", "active delay:")   # نتیجه‌ی عادی تست اکانت‌ها


def log_path_for(msg):
    """خطا -> errors.log؛ بقیه -> shortcut_manager.log."""
    return ERROR_LOG if _RE_ERRLINE.search(msg) and not msg.startswith(_ROUTINE_FAILS) else LOG_FILE
if DATA_NOTE:
    try:
        with open(LOG_FILE, "a", encoding="utf-8") as _f:
            _f.write(time.strftime("%Y-%m-%d %H:%M:%S ") + DATA_NOTE.replace(os.path.expanduser("~"), "~") + "\n")
    except OSError:
        pass
IS_WIN = sys.platform.startswith("win")


def set_dpi_awareness():
    """V8: بدون این، ویندوز پنجره را بیت‌مپ بزرگ می‌کند و تار می‌شود. باید قبل از ساخت Tk صدا زده شود.
    System-DPI (نه Per-Monitor) یعنی مقیاس Tk همان DPI مانیتور اصلی می‌شود (با Tk پایدارتر است).
    خطا = بی‌صدا نادیده. برای خاموش کردن: اجرا با --no-dpi."""
    if not IS_WIN or "--no-dpi" in sys.argv:
        return False
    import ctypes
    try:
        return ctypes.windll.shcore.SetProcessDpiAwareness(1) == 0        # PROCESS_SYSTEM_DPI_AWARE
    except (AttributeError, OSError):
        pass
    try:
        return bool(ctypes.windll.user32.SetProcessDPIAware())
    except (AttributeError, OSError):
        return False


DPI_AWARE = set_dpi_awareness()
NO_WINDOW = 0x08000000 if IS_WIN else 0

APP_VERSION = "2.5"
APP_DIR = app_dir()
SM_DIR = os.path.join(DATA_ROOT, "sm_data")      # داده‌های زمان اجرا: tunnel.json / ai.json / core / cfg / logs

COLORS = {"running": "#9be29b", "cooldown": "#f4a1a1", "soon": "#fff08a", "idle": "#ffffff"}
LABELS = {"running": "● Running", "cooldown": "● Cooldown", "soon": "● Ends < 2 min", "idle": "Idle"}

DEFAULT_SETTINGS = {"ask_tunnel_add": True, "ask_cooldown_add": False, "mini_order": {}, "mini_tr_sort": "active", "default_is_account": False, "ui_mode": "advanced", "ks_mode": "block", "stop_idle": True, "traffic_monitor": True, "topmost": False, "beep": True, "auto_cooldown": False, "geometry": "1000x720",
                    "hidden_cols": [], "proxy_on": False, "proxy_type": "socks5", "proxy_host": "",
                    "proxy_port": "", "proxy_strict": True, "proxy_cover_dir": True,
                    # موتور پروکسی: builtin (تونل داخلی، پیش‌فرض) یا legacy (env + آرگومان + فایروال)
                    # (مقدار قدیمی از نسخه‌های قبلی هم موقع لود به "builtin" مهاجرت می‌کنه)
                    "proxy_engine": "builtin", "proxy_user": "", "proxy_pass": "",
                    # تب انتخاب‌شده: programs / tunnel / ai
                    "tab": "programs",
                    # 9B: نمای تب Programs (table / icontable / icons)، اندازه‌ی آیکون، متن زمان
                    "view_mode": "icons", "view_icons_default": True, "icon_size": "medium", "icon_time": True,
                    # تب Tunnel: مرتب‌سازی [ستون, برعکس] و ستون‌های مخفی جدول اکانت‌ها
                    "acc_sort": ["", False], "acc_hidden": [], "acc_widths": {}, "tun_sub": 0,
                    # Lockdown (9L): پیش‌فرض خاموش؛ lockdown_exit = رفتار Exit: ask | keep | release
                    "lockdown": False, "lockdown_exit": "ask",
                    # 9C.1 سینی و نوتیف‌ها
                    "close_to_tray": False, "close_ask": True, "fw_moved_ok": False, "notify_cooldown": True, "notify_exit": True, "notify_tunnel": True, "notify_info": True,
                    # T3: نقشه‌ی اکانت‌ها (تم روشن، پالس نقطه‌ی فعال، زوم/جابه‌جایی نشست قبل)
                    "map_light": False, "map_pulse": True, "map_view": [1.0, 0.0, 0.0],
                    # M5: حالت Mini (جزئیات و اعتبارسنجی در mini_cfg)
                    "mini": {}, "mini_tray_hint": False,
                    # P5: Tunnel entire system (پیش‌فرض خاموش)؛ ref خالی = اکانت default یا Auto best-ping
                    "tunnel_all": False, "tunnel_all_ref": "",
                    # P6: System proxy ویندوز: off | proxy | pac؛ sysproxy_last = آخرین آدرس اعمال‌شده (برای پاک‌سازی بعد از کرش)
                    "sysproxy": "off", "sysproxy_last": "", "sysproxy_prev": None,
                    # این‌ها قبلا با هر اجرا گم می‌شدند (load کلید بیرون از این دیکشنری را دور می‌ریزد)
                    "autostart": False, "open_on_primary": False, "icon_flag": True, "connect_default_asked": False,
                    "qc_startup": True, "qc_ignore": [], "via_last": "",
                    "arranged": False, "custom_order": [], "sort_key": None, "sort_dir": "asc",
                    # Q5: بازه‌ی delay دوره‌ای اکانت‌های فعال (دقیقه)؛ 0 = خاموش
                    "active_delay_min": 5,
                    # ST10: پاک‌کردن خودکار کش وقتی داده‌ها بیشتر از این (مگابایت) شد؛ 0 = خاموش
                    "storage_auto_mb": 0,
                    # GE1: اجازه‌ی درخواست بیرونی موقعیت خود / پرچم مقصد؛ None = هنوز پرسیده نشده
                    "geo_me_consent": None, "map_dest_geo": None,
                    # رفتار باز شدن: start_in_mini = هر اجرا (دستی یا استارت‌آپ) مستقیم Mini
                    # (load فقط کلیدهای همین دیکشنری را نگه می‌دارد)
                    "start_in_mini": False, "mini_on_minimize": True, "auto_connect": False, "force_last": {}, "force_kinds": [], "force_noacct": False,
                    # LF: تبدیل چیدمان کیبورد با Shift+Click؛ lang = شناسه‌ی زبان ویندوز
                    "layoutfix_enabled": False, "layoutfix_combo": "shift+left", "layoutfix_hotkey": "Ctrl+Alt+K", "layoutfix_lang_a": 0, "layoutfix_lang_b": 0}

# حالت پروکسی هر برنامه: "" = طبق تنظیم کلی | on = همیشه | off = هیچ‌وقت
PROXY_MODES = [("Follow global setting", ""), ("Always use proxy", "on"), ("Never use proxy", "off")]
LOCK_PREFIX = "SMLock-"     # قانون‌های دائمی «فقط تونل» (9A.1)
FW_PREFIX = "SMProxy-"          # اسم قانون‌های فایروال؛ بعدش id آیتم میاد
CHROMIUM_EXES = {"chrome.exe", "msedge.exe", "brave.exe", "vivaldi.exe", "opera.exe", "chromium.exe"}
ENGINES = [("Built-in tunnel (TCP/UDP) - recommended", "builtin"),
              ("Legacy (env vars + args + firewall)", "legacy")]

ALL_COLS = ("name", "status", "elapsed", "cooldown", "tunnel", "net", "target", "start_in", "notes")
HIDEABLE = ALL_COLS[1:]          # ستون Name همیشه نمایش داده می‌شه
COL_TITLES = {"name": "Name", "status": "Status", "elapsed": "Running for", "cooldown": "Cooldown left",
              "tunnel": "Tunnel", "net": "Net", "target": "Target", "start_in": "Start in", "notes": "Notes"}
COL_WIDTHS = {"name": 150, "status": 125, "elapsed": 90, "cooldown": 150, "tunnel": 190, "net": 85, "target": 280,
              "start_in": 160, "notes": 220}

_DIGITS = str.maketrans("۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩", "01234567890123456789")


def ensure_dir(path):
    """پوشه رو (با زیرپوشه‌ها) می‌سازه و مسیرش رو برمی‌گردونه."""
    os.makedirs(path, exist_ok=True)
    return path


def atomic_write_json(path, data, backup=True):
    """ذخیره‌ی اتمیک: اول روی path.tmp می‌نویسه، بعد os.replace. نسخه‌ی قبلی با پسوند .bak نگه داشته می‌شه.
    خطا = OSError (صدا زننده تصمیم می‌گیره چه‌کار کنه)."""
    ensure_dir(os.path.dirname(os.path.abspath(path)))
    tmp = path + ".tmp"
    if backup and os.path.exists(path):
        try:
            shutil.copy2(path, path + ".bak")
        except OSError:
            pass
    with open(tmp, "w", encoding="utf-8") as f:
        big = isinstance(data, dict) and (len(data.get("accounts") or ()) > 500 or "__dpapi__" in data)
        f.write(json.dumps(data, ensure_ascii=False, indent=None if big else 2))     # فایل بزرگ: فشرده و سریع
    os.replace(tmp, path)


def atomic_read_json(path, default=None):
    """JSON رو می‌خونه. فایل نباشه = default. فایل خراب = کپی با پسوند .corrupt و تلاش برای .bak؛
    اگه اونم نبود/خراب بود default."""
    try:
        with open(path, "r", encoding="utf-8-sig") as f:
            return json.load(f)
    except FileNotFoundError:
        return default
    except OSError:
        return default
    except ValueError:
        try:
            shutil.copy2(path, path + ".corrupt")
        except OSError:
            pass
    try:
        with open(path + ".bak", "r", encoding="utf-8-sig") as f:
            return json.load(f)
    except (OSError, ValueError):
        return default


_SECRET_KEYS = (r"password|passwd|pass|pwd|secret|token|api[_-]?key|apikey|authorization|uuid|psk|"
                r"private[_-]?key|username|user")
_RE_KV = re.compile(r"(?i)((?<![A-Za-z0-9_])\"?(?:" + _SECRET_KEYS + r")\"?\s*[:=]\s*)(\"[^\"]*\"|'[^']*'|[^\s,;&\"'}]+)")
_RE_LINK = re.compile(r"(?i)\b(vmess|vless|trojan|ssr?|hysteria2?|hy2|tuic|wireguard|socks5h?|socks|https?)://"
                      r"([^\s\"'<>]*)")
_RE_UUID = re.compile(r"\b[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}\b", re.I)
_RE_KEYS = re.compile(r"\b(?:sk|pk|key|tok)[-_][A-Za-z0-9_\-]{16,}\b|\bBearer\s+[A-Za-z0-9._\-]{12,}", re.I)


def _mask_link(m):
    scheme, rest = m.group(1), m.group(2)
    if scheme.lower() in ("http", "https"):
        # آدرس ساده رو نگه دار، فقط user:pass@ و پارامترهای حساس query رو پنهان کن
        rest = re.sub(r"^[^/@]*@", "***@", rest)
        rest = re.sub(r"(?i)([?&](?:token|key|apikey|api_key|sub|password|pass|secret|auth)=)[^&#]*", r"\1***", rest)
        return f"{scheme}://{rest}"
    return f"{scheme}://***"                    # لینک‌های اشتراک (vmess/vless/...) کامل پنهان می‌شن


_RE_CLI = re.compile(r"(?i)(?<![A-Za-z0-9_-])(--?(?:password|passwd|pass|pwd|secret|token|api-?key|apikey|auth|psk|"
                     r"username|user)(?![A-Za-z0-9_-])(?:\s+|=))(\"[^\"]*\"|'[^']*'|[^\s\"']+)")      # M7.2: --pass x


def mask_secret(text):
    """قبل هر لاگ: UUID، پسورد، کلید API، توکن سابسکریپشن و لینک‌های اشتراک پنهان می‌شن."""
    if text is None:
        return ""
    s = text if isinstance(text, str) else str(text)
    s = _RE_LINK.sub(_mask_link, s)
    s = _RE_KEYS.sub("***", s)                 # قبل key=value: تا "Authorization: Bearer xxx" کامل پنهان بشه
    s = _RE_KV.sub(lambda m: m.group(1) + "***", s)
    s = _RE_CLI.sub(lambda m: m.group(1) + "***", s)
    s = _RE_UUID.sub("****-uuid-****", s)
    return s


def fit_geometry(geom, vx, vy, vw, vh, min_w=700, min_h=400):
    """geometry ذخیره‌شده ("WxH+X+Y") رو با صفحه‌ی فعلی تطبیق می‌ده: اندازه از صفحه بزرگ‌تر نشه و
    پنجره‌ای که (مثلا با حذف مانیتور) بیرون از صفحه افتاده برگرده داخل صفحه.
    (vx, vy, vw, vh) = مستطیل صفحه‌ی مجازی. خروجی: رشته‌ی geometry."""
    m = re.fullmatch(r"\s*(\d+)x(\d+)(?:\+(-?\d+)\+(-?\d+))?\s*", geom or "")
    if not m:
        return DEFAULT_SETTINGS["geometry"]
    w = max(min_w, min(int(m.group(1)), vw))
    h = max(min_h, min(int(m.group(2)), vh))
    if m.group(3) is None:
        return f"{w}x{h}"
    x, y = int(m.group(3)), int(m.group(4))
    # حداقل 120px از عرض و نوار عنوان باید توی صفحه‌ی مجازی دیده بشه؛ وگرنه مختصات رو رها کن (ویندوز خودش جا می‌ده)
    vis_w = min(x + w, vx + vw) - max(x, vx)
    vis_h = min(y + 40, vy + vh) - max(y, vy)
    if vis_w < 120 or vis_h < 30:
        return f"{w}x{h}"
    x = max(vx, min(x, vx + vw - w))       # اگه راست/پایین پنجره بیرونه، بکشونش داخل
    y = max(vy, min(y, vy + vh - h))
    return f"{w}x{h}+{x}+{y}"


def fmt(sec):
    sec = max(0, int(sec))
    h, r = divmod(sec, 3600)
    m, s = divmod(r, 60)
    return f"{h}:{m:02d}:{s:02d}"


def parse_duration(text):
    """
    عدد خالی = دقیقه | 1:30 = ساعت:دقیقه | 1:30:00 = ساعت:دقیقه:ثانیه | 1h30m / 45s / 2m
    خروجی: ثانیه (float) یا None اگه نامعتبر بود. ارقام فارسی هم قبول می‌شه.
    """
    t = (text or "").strip().lower().translate(_DIGITS)
    if not t:
        return None
    m = re.fullmatch(r"(?:(\d+(?:\.\d+)?)\s*h)?\s*(?:(\d+(?:\.\d+)?)\s*m)?\s*(?:(\d+(?:\.\d+)?)\s*s)?", t)
    if m and any(m.groups()):
        h, mi, s = (float(x) if x else 0.0 for x in m.groups())
        return h * 3600 + mi * 60 + s
    if ":" in t:
        parts = [p.strip() for p in t.split(":")]
        if len(parts) in (2, 3) and all(p.isdigit() for p in parts):
            n = [int(p) for p in parts]
            return n[0] * 3600 + n[1] * 60 + (n[2] if len(n) == 3 else 0)
        return None
    if re.fullmatch(r"\d+(?:\.\d+)?", t):
        return float(t) * 60
    return None


def build_command(target):
    """اگه target یه مسیر فایل واقعی باشه (حتی با فاصله) داخل کوتیشن میذاریمش."""
    t = target.strip()
    if os.path.exists(t):
        return f'"{t}"'
    return t


def exe_from_target(target):
    """مسیر exe رو از متن Target درمیاره (با کوتیشن، با آرگومان، یا مسیر خام)."""
    t = (target or "").strip()
    if not t:
        return ""
    if t.startswith('"'):
        j = t.find('"', 1)
        p = t[1:j] if j > 0 else t[1:]
    elif os.path.exists(t):
        p = t
    else:
        m = re.match(r"(.+?\.(?:exe|com))(?:\s|$)", t, re.I)
        p = m.group(1) if m else t.split()[0]
    p = os.path.expandvars(p.strip())
    return os.path.normpath(p) if p else ""


def lnk_exe_name(target):
    """شورتکاتی که exeش خونده نشده: حدس از روی اسم فایل (Unity Hub.lnk -> Unity Hub.exe)."""
    p = (target or "").strip().strip('"')
    if not p.lower().endswith(".lnk"):
        return ""
    return p.replace("/", "\\").rsplit("\\", 1)[-1][:-4] + ".exe"


def item_exe(item):
    """exe آیتم: از Target؛ برای شورتکات، همونی که موقع اجرا از روی پروسه گرفته شده."""
    t = item.get("target", "")
    exe = exe_from_target(t)
    if exe.lower().endswith(".lnk") and item.get("lnk_exe") and item.get("lnk_for") == t:
        return item["lnk_exe"]
    return exe


class ShellProc:
    """پروسه‌ای که ویندوز باز کرده (ShellExecuteEx)؛ همون رابطی که از Popen لازم داریم: pid / _handle / poll."""

    def __init__(self, handle, pid, path, k):
        self._handle, self.pid, self.path, self.k = handle, pid, path, k

    def poll(self):
        if not self._handle:
            return 0
        import ctypes
        code = ctypes.c_ulong()
        if not self.k.GetExitCodeProcess(self._handle, ctypes.byref(code)):
            return 0
        return None if code.value == 259 else code.value      # 259 = STILL_ACTIVE

    def __del__(self):
        if self._handle:
            self.k.CloseHandle(self._handle)


def shell_start(path, cwd, show=1, verb=None, params=None):
    """شورتکات رو خود ویندوز باز می‌کنه و handle پروسه‌ی واقعی رو پس می‌ده (مستقل از خوندن .lnk). خطا = OSError."""
    import ctypes
    from ctypes import wintypes as wt

    class INFO(ctypes.Structure):
        _fields_ = [("cbSize", wt.DWORD), ("fMask", ctypes.c_ulong), ("hwnd", wt.HWND), ("lpVerb", wt.LPCWSTR),
                    ("lpFile", wt.LPCWSTR), ("lpParameters", wt.LPCWSTR), ("lpDirectory", wt.LPCWSTR),
                    ("nShow", ctypes.c_int), ("hInstApp", ctypes.c_void_p), ("lpIDList", ctypes.c_void_p),
                    ("lpClass", wt.LPCWSTR), ("hkeyClass", ctypes.c_void_p), ("dwHotKey", wt.DWORD),
                    ("hIcon", ctypes.c_void_p), ("hProcess", ctypes.c_void_p)]

    shell = ctypes.WinDLL("shell32", use_last_error=True)
    shell.ShellExecuteExW.argtypes = [ctypes.POINTER(INFO)]
    shell.ShellExecuteExW.restype = wt.BOOL
    k = ctypes.WinDLL("kernel32", use_last_error=True)
    k.GetProcessId.argtypes = [ctypes.c_void_p]
    k.GetProcessId.restype = wt.DWORD
    k.GetExitCodeProcess.argtypes = [ctypes.c_void_p, ctypes.POINTER(ctypes.c_ulong)]
    k.CloseHandle.argtypes = [ctypes.c_void_p]
    k.QueryFullProcessImageNameW.argtypes = [ctypes.c_void_p, wt.DWORD, wt.LPWSTR, ctypes.POINTER(wt.DWORD)]
    ctypes.windll.ole32.CoInitialize(None)
    info = INFO(cbSize=ctypes.sizeof(INFO), fMask=0x40 | 0x100, lpVerb=verb, lpFile=path,
                lpParameters=params, lpDirectory=cwd, nShow=show)
    if not shell.ShellExecuteExW(ctypes.byref(info)):
        raise ctypes.WinError(ctypes.get_last_error())
    h = info.hProcess
    if not h:                       # مثلا برنامه‌ی Store: اجرا شده ولی handle نداریم
        return ShellProc(None, 0, None, k)
    buf = ctypes.create_unicode_buffer(1024)
    size = wt.DWORD(1024)
    image = buf.value if k.QueryFullProcessImageNameW(h, 0, buf, ctypes.byref(size)) else None
    return ShellProc(h, k.GetProcessId(h), image, k)


def match_specs(item):
    """
    لیست (kind, value) برای تشخیص پروسه‌های این آیتم.
    اگه فیلد Process پر باشه همون، وگرنه مسیر exe از Target.
    """
    out = []
    for part in re.split(r"[;,|]", item.get("process", "") or ""):
        p = part.strip().strip('"')
        if not p:
            continue
        if any(c in p for c in "\\/:"):
            out.append(("path", os.path.normcase(os.path.normpath(os.path.expandvars(p)))))
        else:
            if "." not in p:
                p += ".exe"
            out.append(("name", p.lower()))
    if not out:
        exe = item_exe(item)
        if exe.lower().endswith((".exe", ".com")):
            out.append(("path", os.path.normcase(exe)))
        if lnk_exe_name(item.get("target", "")):
            out.append(("name", lnk_exe_name(item.get("target", "")).lower()))
    return out


def proc_matches(specs, name, path):
    n = (name or "").lower()
    for kind, val in specs:
        if kind == "name":
            if n == val:
                return True
        else:
            if path:
                if os.path.normcase(os.path.normpath(path)) == val:
                    return True
            elif n == os.path.basename(val).lower():   # مسیر خونده نشد (پروسه‌ی ادمین) -> فقط اسم
                return True
    return False


_EXE_TOKEN = re.compile(r'^\s*(?:"[^"]*"|.*?\.(?:exe|com)\b|\S+)', re.I)


def cmd_args(text):
    """آرگومان‌های یه command line (بدون خود exe)، نرمال‌شده برای مقایسه."""
    text = text or ""
    m = _EXE_TOKEN.match(text)
    rest = text[m.end():] if m else ""
    return re.sub(r"\s+", " ", rest.replace('"', "")).strip().lower()


# ---------------------------------------------------------------------------
# کپی/پیست همه‌جا (همه‌ی Entry/Combobox/Spinbox/Text ها، قبلی و آینده)، با هر چینش کیبورد + منوی راست‌کلیک
# قانون: هر ویجت ورودی جدید از همین مکانیزم (bind_class) استفاده می‌کنه؛ لازم نیست چیزی جدا باشه.
# ---------------------------------------------------------------------------
_EDIT_CLASSES = ("TEntry", "Entry", "TCombobox", "TSpinbox", "Spinbox", "Text")


def _edit_ctrl(e):
    """Ctrl+A/C/V/X/Z/Y با کد کلید ویندوز (فارسی، Caps Lock و ...). با چینش انگلیسی بایندینگ خود Tk مقدم است."""
    w = e.widget
    if IS_WIN:
        if e.state & 0x20000:                      # AltGr
            return None
        k = EditEntry.VK.get(e.keycode)
    else:
        ks = (e.keysym or "").lower()
        k = ks if ks in ("a", "c", "v", "x", "y", "z") else None
    if not k:
        return None
    is_text = isinstance(w, tk.Text)
    try:
        if k == "a":
            if is_text:
                w.tag_add("sel", "1.0", "end-1c")
            else:
                w.selection_range(0, "end")
                w.icursor("end")
        elif k in ("c", "v", "x"):
            w.event_generate({"c": "<<Copy>>", "v": "<<Paste>>", "x": "<<Cut>>"}[k])
        elif is_text:
            w.event_generate("<<Undo>>" if k == "z" else "<<Redo>>")
        else:
            return None
    except tk.TclError:
        return None
    return "break"


def _edit_menu(e):
    """منوی راست‌کلیک Cut/Copy/Paste/Select All روی هر ورودی (EditEntry منوی خودش را دارد)."""
    w = e.widget
    if isinstance(w, EditEntry):
        return None
    is_text = isinstance(w, tk.Text)
    try:
        state = str(w.cget("state"))
    except tk.TclError:
        state = "normal"
    if state == "disabled" and not is_text:
        return None
    try:
        secret = bool(w.cget("show"))
    except tk.TclError:
        secret = False
    ro = state in ("disabled", "readonly")
    try:
        has_sel = bool(w.tag_ranges("sel")) if is_text else bool(w.selection_present())
    except tk.TclError:
        has_sel = False
    w.focus_set()
    m = tk.Menu(w, tearoff=0)
    on, off = "normal", "disabled"
    m.add_command(label="Cut", state=on if has_sel and not ro and not secret else off,
                  command=lambda: w.event_generate("<<Cut>>"))
    m.add_command(label="Copy", state=on if has_sel and not secret else off,
                  command=lambda: w.event_generate("<<Copy>>"))
    m.add_command(label="Paste", state=off if ro else on, command=lambda: w.event_generate("<<Paste>>"))
    m.add_separator()
    m.add_command(label="Select All", state=off if secret else on,
                  command=lambda: _edit_ctrl_select_all(w))
    m.tk_popup(e.x_root, e.y_root)
    return "break"


def _edit_ctrl_select_all(w):
    try:
        if isinstance(w, tk.Text):
            w.tag_add("sel", "1.0", "end-1c")
        else:
            w.selection_range(0, "end")
            w.icursor("end")
    except tk.TclError:
        pass


def _wrap_words(e):
    """B1: در هیچ جعبه‌ی متنی کلمه از وسط شکسته نشود (wrap=char -> word؛ none دست نمی‌خورد)."""
    try:
        if str(e.widget.cget("wrap")) == "char":
            e.widget.configure(wrap="word")
    except (tk.TclError, AttributeError):
        pass


def install_edit_support(root):
    root.bind_class("Text", "<Map>", _wrap_words, add="+")
    for cls in _EDIT_CLASSES:
        root.bind_class(cls, "<Control-KeyPress>", _edit_ctrl, add="+")
        root.bind_class(cls, "<Button-3>", _edit_menu, add="+")


class ProxyError(Exception):
    pass


class NeedAdmin(ProxyError):
    pass


def is_admin():
    if not IS_WIN:
        return False
    try:
        import ctypes
        return bool(ctypes.windll.shell32.IsUserAnAdmin())
    except Exception:
        return False


def ipv4_except(ip):
    """رنج‌های IPv4 که همه‌ی آدرس‌ها به جز ip رو پوشش می‌دن (برای قانون Block فایروال)."""
    n = int(ipaddress.IPv4Address(ip))
    parts = []
    if n > 0:
        parts.append(f"0.0.0.0-{ipaddress.IPv4Address(n - 1)}")
    if n < 0xFFFFFFFF:
        parts.append(f"{ipaddress.IPv4Address(n + 1)}-255.255.255.255")
    return ",".join(parts)


LOCAL_V4 = ("127.0.0.0/8", "10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16", "169.254.0.0/16")
LOCAL_V6_EXCEPT = ("::2-fbff:ffff:ffff:ffff:ffff:ffff:ffff:ffff,fe00::-fe7f:ffff:ffff:ffff:ffff:ffff:ffff:ffff,"
                   "fec0::-ffff:ffff:ffff:ffff:ffff:ffff:ffff:ffff")   # همه‌ی IPv6 جز ::1 / fc00::/7 / fe80::/10
NO_PROXY_LOCAL = ",".join(("localhost", "127.0.0.1", "::1", ".local", ".lan") + LOCAL_V4)
CHROMIUM_BYPASS_LOCAL = ";".join(("localhost", "127.0.0.1", "[::1]", "*.local", "*.lan") + LOCAL_V4)


def is_local_ip(ip):
    a = ipaddress.ip_address(ip)
    return any(a in ipaddress.ip_network(n) for n in LOCAL_V4)


def ipv4_except_local(ip):
    """مثل ipv4_except ولی لوکال/LAN هم آزاد می‌مونه."""
    nets = [ipaddress.ip_network(n) for n in LOCAL_V4 + (ip + "/32",)]
    nxt, parts = 0, []
    for lo, hi in sorted((int(n.network_address), int(n.broadcast_address)) for n in nets):
        if lo > nxt:
            parts.append(f"{ipaddress.IPv4Address(nxt)}-{ipaddress.IPv4Address(lo - 1)}")
        nxt = max(nxt, hi + 1)
    if nxt <= 0xFFFFFFFF:
        parts.append(f"{ipaddress.IPv4Address(nxt)}-255.255.255.255")
    return ",".join(parts)


def ports_except(port):
    parts = []
    if port > 1:
        parts.append(f"1-{port - 1}")
    if port < 65535:
        parts.append(f"{port + 1}-65535")
    return ",".join(parts)


def ip_complement(cls, nets, first=0):
    """همه‌ی آدرس‌ها به‌جز nets، به شکل بازه‌ی netsh. cls = IPv4Address یا IPv6Address."""
    nxt, parts, top = first, [], (1 << cls(0).max_prefixlen) - 1
    for n in sorted((ipaddress.ip_network(x) for x in nets), key=lambda n: int(n.network_address)):
        lo, hi = int(n.network_address), int(n.broadcast_address)
        if lo > nxt:
            parts.append(f"{cls(nxt)}-{cls(lo - 1)}")
        nxt = max(nxt, hi + 1)
    if nxt <= top:
        parts.append(f"{cls(nxt)}-{cls(top)}")
    return ",".join(parts)


def lock_rule_specs():
    """(localip, remoteip) قانون‌های Block: هر اتصال اینترنتی که مبدأش کارت TUN نباشه بسته می‌شه؛ LAN آزاد."""
    v4 = (ip_complement(ipaddress.IPv4Address, ["172.19.0.0/30"]),
          ip_complement(ipaddress.IPv4Address, LOCAL_V4 + ("224.0.0.0/4", "255.255.255.255/32")))
    v6 = (ip_complement(ipaddress.IPv6Address, ["fdfe:dcba:9876::/126"], first=2), "2000::/3,64:ff9b::/96")
    return [v4, v6]


def firewall_enabled():
    """Windows Firewall برای هر سه پروفایل روشنه؟ (خاموش = قفل بی‌اثر)."""
    try:
        import winreg
        base = r"SYSTEM\CurrentControlSet\Services\SharedAccess\Parameters\FirewallPolicy"
        for prof in ("DomainProfile", "StandardProfile", "PublicProfile"):
            with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, base + "\\" + prof) as k:
                if not winreg.QueryValueEx(k, "EnableFirewall")[0]:
                    return False
        return True
    except (ImportError, OSError):
        return False


