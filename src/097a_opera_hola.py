# ---------------------------------------------------------------------------
# Opera VPN: کلاینت داخلی پایتون (بدون هسته و دانلود)
# برنامه -> sing-box -> HTTP CONNECT روی 127.0.0.1 -> OperaTunnel -> پروکسی Opera
# فقط TCP. اعتبارنامه‌ها فقط در حافظه‌اند و در لاگ/دیسک نمی‌آیند.
# بازنویسی بخشی از opera-proxy (MIT License, Copyright (c) 2021 Snawoot):
#   Permission is hereby granted, free of charge, to any person obtaining a copy of this software and
#   associated documentation files (the "Software"), to deal in the Software without restriction, including
#   without limitation the rights to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
#   copies of the Software, and to permit persons to whom the Software is furnished to do so, subject to the
#   following conditions: The above copyright notice and this permission notice shall be included in all
#   copies or substantial portions of the Software. THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF
#   ANY KIND, EXPRESS OR IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY, FITNESS
#   FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE AUTHORS OR COPYRIGHT HOLDERS BE
#   LIABLE FOR ANY CLAIM, DAMAGES OR OTHER LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE,
#   ARISING FROM, OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE SOFTWARE.
# ---------------------------------------------------------------------------
import select
import ssl

OPERA_API_HOST = "api2.sec-tunnel.com"
# API بدون SNI گواهی خودامضا می‌دهد؛ دو سرور دارد (77.111.246.162 و .163) با دو گواهی ثابت. فقط همین دو پذیرفته می‌شوند.
OPERA_API_PINS = ("531e5c85ebb28975dff378a2f7d1b699991ce86d30e84ee6467b95ab9009876c",
                  "dd21aedc1b565653727cea2e6bc003c4927931afaca5ef2aa4383673cd8eddf2")
OPERA_API_LOGIN = "se0316"       # ثابت خود کلاینت Opera، مال کاربر نیست
OPERA_API_SECRET = "SILrMEPBmJuhomxWkfm3JalqHX2Eheg1YhlEZiMh8II"
OPERA_CLIENT_TYPE = "se0316"
OPERA_HEADERS = {
    "SE-Client-Version": "Stable 114.0.5282.21",
    "SE-Operating-System": "Windows",
    "User-Agent": ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) "
                   "Chrome/128.0.0.0 Safari/537.36 OPR/114.0.0.0"),
}
OPERA_REFRESH_S = 4 * 3600
OPERA_RETRY_S = 30
OPERA_TIMEOUT_S = 20
OPERA_IDLE_S = 600
# ریشه‌های فهرست Mozilla که گواهی سرورهای Opera به آن‌ها می‌رسد و ممکن است در انبار ویندوز نباشند
# (اولی USERTrust ECC؛ دومی ISRG Root X2 برای زنجیره‌ی Let's Encrypt)
OPERA_ROOT_PEM = """-----BEGIN CERTIFICATE-----
MIICjzCCAhWgAwIBAgIQXIuZxVqUxdJxVt7NiYDMJjAKBggqhkjOPQQDAzCBiDEL
MAkGA1UEBhMCVVMxEzARBgNVBAgTCk5ldyBKZXJzZXkxFDASBgNVBAcTC0plcnNl
eSBDaXR5MR4wHAYDVQQKExVUaGUgVVNFUlRSVVNUIE5ldHdvcmsxLjAsBgNVBAMT
JVVTRVJUcnVzdCBFQ0MgQ2VydGlmaWNhdGlvbiBBdXRob3JpdHkwHhcNMTAwMjAx
MDAwMDAwWhcNMzgwMTE4MjM1OTU5WjCBiDELMAkGA1UEBhMCVVMxEzARBgNVBAgT
Ck5ldyBKZXJzZXkxFDASBgNVBAcTC0plcnNleSBDaXR5MR4wHAYDVQQKExVUaGUg
VVNFUlRSVVNUIE5ldHdvcmsxLjAsBgNVBAMTJVVTRVJUcnVzdCBFQ0MgQ2VydGlm
aWNhdGlvbiBBdXRob3JpdHkwdjAQBgcqhkjOPQIBBgUrgQQAIgNiAAQarFRaqflo
I+d61SRvU8Za2EurxtW20eZzca7dnNYMYf3boIkDuAUU7FfO7l0/4iGzzvfUinng
o4N+LZfQYcTxmdwlkWOrfzCjtHDix6EznPO/LlxTsV+zfTJ/ijTjeXmjQjBAMB0G
A1UdDgQWBBQ64QmG1M8ZwpZ2dEl23OA1xmNjmjAOBgNVHQ8BAf8EBAMCAQYwDwYD
VR0TAQH/BAUwAwEB/zAKBggqhkjOPQQDAwNoADBlAjA2Z6EWCNzklwBBHU6+4WMB
zzuqQhFkoJ2UOQIReVx7Hfpkue4WQrO/isIJxOzksU0CMQDpKmFHjFJKS04YcPbW
RNZu9YO6bVi9JNlWSOrvxKJGgYhqOkbRqZtNyWHa0V1Xahg=
-----END CERTIFICATE-----
-----BEGIN CERTIFICATE-----
MIICGzCCAaGgAwIBAgIQQdKd0XLq7qeAwSxs6S+HUjAKBggqhkjOPQQDAzBPMQsw
CQYDVQQGEwJVUzEpMCcGA1UEChMgSW50ZXJuZXQgU2VjdXJpdHkgUmVzZWFyY2gg
R3JvdXAxFTATBgNVBAMTDElTUkcgUm9vdCBYMjAeFw0yMDA5MDQwMDAwMDBaFw00
MDA5MTcxNjAwMDBaME8xCzAJBgNVBAYTAlVTMSkwJwYDVQQKEyBJbnRlcm5ldCBT
ZWN1cml0eSBSZXNlYXJjaCBHcm91cDEVMBMGA1UEAxMMSVNSRyBSb290IFgyMHYw
EAYHKoZIzj0CAQYFK4EEACIDYgAEzZvVn4CDCuwJSvMWSj5cz3es3mcFDR0HttwW
+1qLFNvicWDEukWVEYmO6gbf9yoWHKS5xcUy4APgHoIYOIvXRdgKam7mAHf7AlF9
ItgKbppbd9/w+kHsOdx1ymgHDB/qo0IwQDAOBgNVHQ8BAf8EBAMCAQYwDwYDVR0T
AQH/BAUwAwEB/zAdBgNVHQ4EFgQUfEKWrt5LSDv6kviejM9ti6lyN5UwCgYIKoZI
zj0EAwMDaAAwZQIwe3lORlCEwkSHRhtFcP9Ymd70/aTSVaYgLXTWNLxBo1BfASdW
tL4ndQavEi51mI38AjEAi/V3bNTIZargCyzuFJ0nN6T5U6VR5CmD1/iQMVtCnwr1
/q4AaOeMSQ+2b1tbFfLn
-----END CERTIFICATE-----
"""


def _sha1_upper(text):
    return hashlib.sha1(text.encode("utf-8")).hexdigest().upper()


def opera_digest_header(challenge, method, uri, user, password, cnonce=None, nc=1):
    """سرآیند Authorization برای چالش Digest (MD5 یا SHA-256)."""
    f = {k.lower(): (a or b) for k, a, b in re.findall(r'(\w+)=(?:"([^"]*)"|([^\s,]+))', challenge or "")}
    algo = f.get("algorithm", "MD5")
    make = {"MD5": hashlib.md5, "SHA-256": hashlib.sha256}.get(algo.upper())
    if not challenge.lower().startswith("digest") or make is None or "nonce" not in f:
        raise CoreError("Opera: unsupported authentication challenge")

    def h(s):
        return make(s.encode("utf-8")).hexdigest()

    realm, nonce = f.get("realm", ""), f["nonce"]
    ha1, ha2 = h(f"{user}:{realm}:{password}"), h(f"{method}:{uri}")
    out = f'Digest username="{user}", realm="{realm}", nonce="{nonce}", uri="{uri}", algorithm={algo}'
    if "auth" in [q.strip() for q in f.get("qop", "").split(",")]:
        cnonce = cnonce or secrets.token_hex(8)
        count = f"{nc:08x}"
        out += f', qop=auth, nc={count}, cnonce="{cnonce}", response="{h(f"{ha1}:{nonce}:{count}:{cnonce}:auth:{ha2}")}"'
    else:
        out += f', response="{h(f"{ha1}:{nonce}:{ha2}")}"'
    if "opaque" in f:
        out += f', opaque="{f["opaque"]}"'
    return out


def opera_dial(host, port, via=None):
    """اتصال TCP؛ via = پورت پروکسی HTTP محلی (حلقه‌ی قبلی زنجیره) روی 127.0.0.1."""
    if not via:
        return socket.create_connection((host, port), OPERA_TIMEOUT_S)
    sock = socket.create_connection(("127.0.0.1", int(via)), OPERA_TIMEOUT_S)
    try:
        sock.sendall(f"CONNECT {host}:{port} HTTP/1.1\r\nHost: {host}:{port}\r\n\r\n".encode("ascii"))
        head, rest = _read_head(sock)
        status = head.split(b"\r\n", 1)[0].split()
        if len(status) < 2 or status[1] != b"200" or rest:
            raise CoreError("Chain: the previous hop refused the connection")
    except (OSError, CoreError):
        sock.close()
        raise
    return sock


class OperaApiConnection(http.client.HTTPConnection):
    """HTTPS به API: بدون SNI، و گواهی سرور باید یکی از OPERA_API_PINS باشد (پیش از فرستادن هر داده)."""

    def __init__(self, via=None):
        super().__init__(OPERA_API_HOST, 443, timeout=OPERA_TIMEOUT_S)
        self.via = via

    def connect(self):
        context = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
        context.check_hostname = False
        context.verify_mode = ssl.CERT_NONE          # بررسی با pin، بلافاصله بعد از دست‌دادن
        raw = opera_dial(self.host, self.port, self.via)
        try:
            tls = context.wrap_socket(raw)
        except OSError:
            raw.close()
            raise
        if hashlib.sha256(tls.getpeercert(binary_form=True)).hexdigest() not in OPERA_API_PINS:
            tls.close()
            raise CoreError("Opera: the API certificate has changed")
        self.sock = tls


class OperaClient:
    """API ثبت‌نام ناشناس. پروکسی سیستم استفاده نمی‌شود."""

    def __init__(self, connect=None, via=None):
        self.connect = connect or (lambda: OperaApiConnection(via))
        self.cookies = {}
        self.email = self.email_password = ""
        self.device_id = self.password = ""

    def _post(self, name, params):
        path = "/v4/" + name
        body = urllib.parse.urlencode(params)
        auth = ""
        for _attempt in range(2):
            headers = dict(OPERA_HEADERS)
            headers.update({"Content-Type": "application/x-www-form-urlencoded", "Accept": "application/json"})
            if auth:
                headers["Authorization"] = auth
            if self.cookies:
                headers["Cookie"] = "; ".join(f"{k}={v}" for k, v in self.cookies.items())
            conn = self.connect()
            try:
                conn.request("POST", path, body, headers)
                r = conn.getresponse()
                data = r.read(131072)
                for cookie in r.msg.get_all("Set-Cookie") or []:
                    k, _sep, v = cookie.split(";", 1)[0].partition("=")
                    self.cookies[k.strip()] = v.strip()
                status, challenge = r.status, r.getheader("WWW-Authenticate") or ""
            finally:
                conn.close()
            if status == 401 and not auth:
                auth = opera_digest_header(challenge, "POST", path, OPERA_API_LOGIN, OPERA_API_SECRET)
                continue
            break
        if status != 200:
            raise CoreError(f"Opera: {name} failed (HTTP {status})")
        try:
            res = json.loads(data.decode("utf-8"))
            (code, message), = res["return_code"].items()
        except (ValueError, KeyError, AttributeError, TypeError):
            raise CoreError(f"Opera: {name} returned an unreadable answer")
        if str(code) != "0":
            raise CoreError(f"Opera: {name} failed (code {code}: {str(message)[:80]})")
        return res.get("data")

    def register(self):
        """هویت ناشناس تازه + دستگاه."""
        self.cookies = {}
        self.email = f"{base64.b64encode(os.urandom(32)).decode()}@{OPERA_CLIENT_TYPE}.best.vpn"
        self.email_password = _sha1_upper(self.email)
        self._post("register_subscriber", {"email": self.email, "password": self.email_password})
        data = self._post("register_device", {"client_type": OPERA_CLIENT_TYPE,
                                              "device_hash": os.urandom(20).hex().upper(),
                                              "device_name": "Opera-Browser-Client"})
        self.device_id, self.password = data["device_id"], data["device_password"]

    def refresh(self):
        self.cookies = {}
        self._post("subscriber_login", {"login": self.email, "password": self.email_password,
                                        "client_type": OPERA_CLIENT_TYPE})
        self.password = self._post("device_generate_password", {"device_id": self.device_id})["device_password"]

    def regions(self):
        data = self._post("geo_list", {"device_id": _sha1_upper(self.device_id)})
        found = [str(g["country_code"]).upper() for g in (data or {}).get("geos") or [] if g.get("country_code")]
        # سرور گاهی فهرست خالی (null) می‌دهد؛ این سه منطقه ثابت خود Opera هستند
        return found or ["EU", "AS", "AM"]

    def discover(self, region):
        """-> [(ip, port, نام گواهی)]"""
        # قالب خود API: "EU",,  (بدون آن کد 801 می‌دهد)
        data = self._post("discover", {"serial_no": _sha1_upper(self.device_id), "requested_geo": f'"{region}",,'})
        out = []
        for e in (data or {}).get("ips") or []:
            cc = str((e.get("geo") or {}).get("country_code") or region).lower()
            host = str(e.get("host") or "").strip() or f"{cc}0.sec-tunnel.com"
            out.append((str(e["ip"]), int((e.get("ports") or [443])[0]), host))
        return out

    def auth_header(self):
        token = f"{_sha1_upper(self.device_id)}:{self.password}".encode("utf-8")
        return "Basic " + base64.b64encode(token).decode("ascii")


def opera_name_matches(cert, host):
    host = host.lower()
    for kind, value in cert.get("subjectAltName", ()):
        value = value.lower()
        if kind == "DNS" and (value == host or (value.startswith("*.") and "." in host
                                                and host.split(".", 1)[1] == value[2:])):
            return True
    return False


def opera_tls(sock, host, context=None, name="Opera"):
    """TLS بدون SNI؛ زنجیره‌ی گواهی و نام host هر دو بررسی می‌شوند."""
    if context is None:
        context = ssl.create_default_context()
        context.load_verify_locations(cadata=OPERA_ROOT_PEM)
    context.check_hostname = False              # نام را خودمان بررسی می‌کنیم (SNI فرستاده نمی‌شود)
    context.verify_mode = ssl.CERT_REQUIRED
    tls = context.wrap_socket(sock)
    if not opera_name_matches(tls.getpeercert(), host):
        tls.close()
        raise CoreError(f"{name}: the server certificate does not match its name")
    return tls


def _read_head(sock):
    """تا پایان سرآیندها. -> (سرآیند، بایت‌های اضافه)."""
    buf = b""
    while b"\r\n\r\n" not in buf:
        chunk = sock.recv(4096)
        if not chunk or len(buf) > 16384:
            raise OSError("bad proxy message")
        buf += chunk
    head, _sep, rest = buf.partition(b"\r\n\r\n")
    return head, rest


def _relay(a, b, stop):
    other = {a: b, b: a}
    idle = time.time()
    while not stop.is_set() and time.time() - idle < OPERA_IDLE_S:
        ready = [s for s in other if isinstance(s, ssl.SSLSocket) and s.pending()]
        if not ready:
            ready = select.select([a, b], [], [], 1.0)[0]
        for s in ready:
            data = s.recv(65536)
            if not data:
                return
            other[s].sendall(data)
            idle = time.time()


class OperaTunnel:
    """یک منطقه = یک پورت محلی. start() شبکه می‌خواهد و باید بیرون از thread رابط صدا زده شود."""

    def __init__(self, region, port, log=None, client=None, context=None, via=None, lazy=False):
        self.region, self.port = region, int(port)
        self.log = log or (lambda m: None)
        self.via = via
        self.client = client or OperaClient(via=via)
        self.name = getattr(self.client, "name", "Opera")
        self.context = context
        self.servers = []
        self.stopping = threading.Event()
        self.listener = None
        self.lazy = lazy                   # ثبت‌نام با اولین اتصال (Hola ده‌ها کشور دارد)
        self._lock = threading.Lock()
        self._blocked_until = 0

    def _fetch_servers(self):
        self.client.register()
        found = self.client.discover(self.region)
        if not found:
            raise CoreError(f"{self.name}: no server for region {self.region}")
        self.servers = found

    def _ensure(self):
        if self.servers:
            return
        with self._lock:
            if self.servers:
                return
            if time.time() < self._blocked_until:
                raise CoreError(f"{self.name}: waiting before the next try")
            try:
                self._fetch_servers()
            except (OSError, CoreError, KeyError, TypeError, ValueError, http.client.HTTPException) as e:
                wait = 600 if "ban" in str(e) else OPERA_RETRY_S
                self._blocked_until = time.time() + wait
                if isinstance(e, (OSError, CoreError)):
                    raise
                raise CoreError(f"{self.name}: could not get a server ({type(e).__name__})")

    def start(self):
        if not self.lazy:
            self._fetch_servers()
        ls = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        try:
            ls.bind(("127.0.0.1", self.port))
            ls.listen(128)
        except OSError:
            ls.close()
            raise CoreError(f"{self.name}: the local port is in use")
        ls.settimeout(0.5)
        self.listener = ls
        self.port = ls.getsockname()[1]
        threading.Thread(target=self._accept, daemon=True).start()
        threading.Thread(target=self._refresh, daemon=True).start()

    def stop(self):
        self.stopping.set()
        if self.listener is not None:
            self.listener.close()
            self.listener = None

    def _refresh(self):
        period = getattr(self.client, "refresh_s", OPERA_REFRESH_S)
        wait = period
        while not self.stopping.wait(wait):
            if not self.servers:
                continue
            try:
                self.client.refresh()
                wait = period
            except (OSError, CoreError, KeyError, TypeError, http.client.HTTPException) as e:
                self.log(f"{self.name.lower()}: refresh failed: {e if isinstance(e, CoreError) else type(e).__name__}")
                wait = OPERA_RETRY_S

    def _accept(self):
        ls = self.listener
        while not self.stopping.is_set():
            try:
                conn, _addr = ls.accept()
            except socket.timeout:
                continue
            except OSError:
                return
            threading.Thread(target=self._serve, args=(conn,), daemon=True).start()

    def open_upstream(self, target):
        """CONNECT به مقصد از اولین سرور سالم؛ سرور خراب به آخر فهرست می‌رود."""
        self._ensure()
        error = None
        for server in list(self.servers):
            ip, port, host = server
            raw = up = None
            try:
                raw = opera_dial(ip, port, self.via)
                up = opera_tls(raw, host, self.context, self.name)
                up.sendall((f"CONNECT {target} HTTP/1.1\r\nHost: {target}\r\n"
                            f"Proxy-Authorization: {self.client.auth_header()}\r\n\r\n").encode("ascii"))
                head, rest = _read_head(up)
                status = head.split(b"\r\n", 1)[0].split()
                if len(status) < 2 or status[1] != b"200":
                    code = status[1].decode("ascii", "replace")[:3] if len(status) > 1 else "?"
                    raise CoreError(f"{self.name}: the server refused the connection (HTTP {code})")
                return up, rest
            except (OSError, CoreError) as e:
                error = e
                for s in (up, raw):
                    if s is not None:
                        s.close()
                if server in self.servers:
                    self.servers.remove(server)
                    self.servers.append(server)
        raise error or CoreError(f"{self.name}: no server")

    def _serve(self, conn):
        up = None
        try:
            conn.settimeout(OPERA_TIMEOUT_S)
            head, early = _read_head(conn)
            parts = head.split(b"\r\n", 1)[0].decode("ascii").split()
            if len(parts) != 3 or parts[0] != "CONNECT" or not re.fullmatch(r"[\w.\-\[\]:]+:\d{1,5}", parts[1]):
                conn.sendall(b"HTTP/1.1 405 Method Not Allowed\r\nContent-Length: 0\r\n\r\n")
                return
            try:
                up, rest = self.open_upstream(parts[1])
            except (OSError, CoreError) as e:
                why = e if isinstance(e, CoreError) else getattr(e, "verify_message", "") or type(e).__name__
                self.log(f"{self.name.lower()}: connection failed: {why}")
                conn.sendall(b"HTTP/1.1 502 Bad Gateway\r\nContent-Length: 0\r\n\r\n")
                return
            conn.sendall(b"HTTP/1.1 200 Connection established\r\n\r\n" + rest)
            if early:
                up.sendall(early)
            _relay(conn, up, self.stopping)
        except (OSError, ValueError):
            pass
        finally:
            conn.close()
            if up is not None:
                up.close()


# ---------- OH6: چرخه‌ی عمر پروکسی‌ها کنار هسته ----------
def opera_sidecar(cfg_path):
    return os.path.splitext(cfg_path)[0] + ".opera.json"


class OperaManager:
    """هر اکانت یک OperaTunnel؛ ثبت‌نام در thread و با backoff تا موفق شود."""

    def __init__(self, log=None, jobtr=None):
        self.log = log or (lambda m: None)
        self.jobtr = jobtr
        self.stopping = threading.Event()
        self.tunnels = []
        self.lock = threading.Lock()

    def start(self, side):
        self.stop()
        with open(side, encoding="utf-8") as f:
            entries = json.load(f).get("accounts") or []
        self.stopping = stopping = threading.Event()
        for e in entries:
            threading.Thread(target=self._run, args=(e, stopping), daemon=True).start()

    def _run(self, entry, stopping):
        wait = 2
        while not stopping.is_set():
            client = HolaClient(via=entry.get("via")) if entry.get("provider") == "hola" else None
            if entry.get("provider") == "tor":       # TO8: کلاینت خودمان sm-tor (097b)
                tunnel = TorTunnel(entry["region"], entry["port"], log=self.log, via=entry.get("via"), jobtr=self.jobtr)
            else:
                tunnel = OperaTunnel(entry["region"], entry["port"], log=self.log, client=client,
                                     via=entry.get("via"), lazy=client is not None)
            try:
                tunnel.start()
            except (OSError, CoreError, KeyError, TypeError, ValueError, http.client.HTTPException) as e:
                self.log(f"{entry.get('provider') or 'opera'}: start failed: {e if isinstance(e, CoreError) else type(e).__name__}")
                stopping.wait(wait)
                wait = min(wait * 2, 60)
                continue
            with self.lock:
                if stopping.is_set():
                    tunnel.stop()
                else:
                    self.tunnels.append(tunnel)
            return

    def stop(self):
        with self.lock:
            self.stopping.set()
            for t in self.tunnels:
                t.stop()
            self.tunnels = []


# ---------- Hola: کلاینت داخلی (OH برای Hola) ----------
# بازنویسی بخشی از hola-proxy (MIT License, Copyright (c) 2020 Snawoot)؛ متن مجوز همان است که بالای فایل آمده.
# فقط سرورهای direct (دیتاسنتر)؛ lum و peer هرگز. همان OperaTunnel با client دیگر پروکسی محلی را می‌سازد.
HOLA_API_HOST = "client.hola.org"
HOLA_STORE_HOST = "clients2.google.com"
HOLA_EXT_ID = "gkojfkhlekighikafcpjkiklfbnlmeio"
HOLA_EXT_FALLBACK = "999.999.999"
HOLA_REFRESH_S = 48 * 3600
HOLA_LIMIT = 3
HOLA_USER_AGENT = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) "
                   "Chrome/135.0.0.0 Safari/537.36")


class HolaApiConnection(http.client.HTTPConnection):
    """HTTPS معمولی با بررسی کامل گواهی؛ via = حلقه‌ی قبلی زنجیره."""

    default_port = 443

    def __init__(self, host, via=None):
        super().__init__(host, 443, timeout=OPERA_TIMEOUT_S)
        self.via = via

    def connect(self):
        raw = opera_dial(self.host, self.port, self.via)
        try:
            self.sock = ssl.create_default_context().wrap_socket(raw, server_hostname=self.host)
        except OSError:
            raw.close()
            raise


class HolaClient:
    """همان رابط OperaClient: register / discover / auth_header / refresh. پروکسی سیستم استفاده نمی‌شود."""

    name = "Hola"
    refresh_s = HOLA_REFRESH_S

    def __init__(self, connect=None, via=None):
        self.connect = connect or (lambda host: HolaApiConnection(host, via))
        self.ext_ver = ""
        self.user_id = self.agent_key = ""
        self.session_key = None
        self._region = ""

    def _request(self, method, host, path, query=None, form=None):
        headers = {"User-Agent": HOLA_USER_AGENT}
        body = None
        if form is not None:
            body = urllib.parse.urlencode(form)
            headers["Content-Type"] = "application/x-www-form-urlencoded"
        if query:
            path += "?" + urllib.parse.urlencode(query)
        conn = self.connect(host)
        try:
            conn.request(method, path, body, headers)
            r = conn.getresponse()
            data = r.read(262144)
            status = r.status
        finally:
            conn.close()
        if status not in (200, 201, 202, 204):
            raise CoreError(f"Hola: the service refused the request (HTTP {status})")
        return data

    def _json(self, *args, **kwargs):
        try:
            return json.loads(self._request(*args, **kwargs).decode("utf-8"))
        except ValueError:
            raise CoreError("Hola: unreadable answer from the service")

    def extension_version(self):
        """نسخه‌ی افزونه از فروشگاه Chrome؛ اگر در دسترس نبود مقدار ثابت."""
        try:
            x = urllib.parse.urlencode({"id": HOLA_EXT_ID, "uc": ""})
            data = self._request("GET", HOLA_STORE_HOST, "/service/update2/crx",
                                 query={"prodversion": "113.0", "acceptformat": "crx2,crx3", "x": x})
            found = re.search(rb'<updatecheck\b[^>]*?\sversion="([0-9.]+)"', data)
            if found:
                return found.group(1).decode("ascii")
        except (OSError, CoreError, http.client.HTTPException):
            pass
        return HOLA_EXT_FALLBACK

    def regions(self):
        data = self._json("GET", HOLA_API_HOST, "/client_cgi/vpn_countries.json", query={"browser": "chrome"})
        if not isinstance(data, list):
            raise CoreError("Hola: unreadable country list")
        found = sorted({c.upper() for c in data if isinstance(c, str) and re.fullmatch("[a-z]{2}", c)})
        if not found:
            raise CoreError("Hola: empty country list")
        return found

    def register(self):
        """شناسه‌ی ناشناس تازه + کلید نشست."""
        self.ext_ver = self.ext_ver or self.extension_version()
        user_id = secrets.token_hex(16)
        data = self._json("POST", HOLA_API_HOST, "/client_cgi/background_init",
                          query={"uuid": user_id}, form={"login": "1", "ver": self.ext_ver})
        if not isinstance(data, dict):
            raise CoreError("Hola: unreadable answer from the service")
        if data.get("blocked"):
            kind = "permanent" if data.get("permanent") else "temporary"
            raise CoreError(f"Hola: {kind} ban from the service")
        if "key" not in data:
            raise CoreError("Hola: the service gave no session")
        self.user_id, self.session_key = user_id, data["key"]

    def discover(self, region):
        """-> [(ip, port, نام گواهی)]؛ کلید اتصال را هم نگه می‌دارد."""
        data = self._json("POST", HOLA_API_HOST, "/client_cgi/zgettunnels", query={
            "country": region.lower(), "limit": str(HOLA_LIMIT), "ping_id": str(secrets.randbelow(10 ** 9) / 10 ** 9),
            "ext_ver": self.ext_ver, "browser": "chrome", "product": "cws", "uuid": self.user_id,
            "session_key": str(self.session_key), "is_premium": "0"})
        try:
            ports = data["port"]
            port = int(ports.get("trial") or ports["direct"])
            protocols = data.get("protocol") or {}
            out = [(str(ip), port, str(host)) for host, ip in data["ip_list"].items()
                   if str(protocols.get(host, "")).lower() == "http"]
            key = str(data["agent_key"])
        except (KeyError, TypeError, ValueError, AttributeError):
            raise CoreError("Hola: unreadable server list")
        if out:
            self.agent_key = key
            self._region = region
        return out

    def refresh(self):
        """کلید تازه؛ فهرست سرورها همان قبلی می‌ماند (مثل مرجع)."""
        fresh = HolaClient(connect=self.connect)
        fresh.ext_ver = self.ext_ver
        fresh.register()
        if not fresh.discover(self._region):
            raise CoreError("Hola: no server while renewing the key")
        self.user_id, self.session_key, self.agent_key = fresh.user_id, fresh.session_key, fresh.agent_key

    def auth_header(self):
        token = f"user-uuid-{self.user_id}-is_prem-0:{self.agent_key}".encode("utf-8")
        return "basic " + base64.b64encode(token).decode("ascii")
