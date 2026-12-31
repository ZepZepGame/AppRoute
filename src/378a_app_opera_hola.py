    # ---------- Opera VPN (OH4/OH5): یک اشتراک opera:// و منطقه‌ها زیرمجموعه‌اش ----------
    def opera_add(self, name=None, parent=None):
        with self.tstore.lock:
            sub = next((s for s in self.tstore.data["subs"] if s["url"] == "opera://"), None)
        if sub is None:
            if not messagebox.askokcancel("Opera VPN", fa_text(
                    "This is an unofficial use of the Opera VPN service. The service provider can see your traffic. "
                    "Continue?"), parent=parent or self):
                return
            with self.tstore.lock:
                sub = self.tstore.add_sub(name or "Opera VPN", "opera://")
            self.tstore.save()
        elif name and name != "Opera":            # از پنجره‌ی افزودن اسم تازه داده شد
            sub["name"] = name
            self.tstore.save()
        self.sub_update_async(sub["id"], self.sub_added_done)
        self.subs_refresh()
        return True

    def hola_add(self, name=None, parent=None):
        with self.tstore.lock:
            sub = next((s for s in self.tstore.data["subs"] if s["url"] == "hola://"), None)
        if sub is None:
            if not messagebox.askokcancel("Hola VPN", fa_text(
                    "This is an unofficial use of the Hola VPN service. The service provider can see your traffic. "
                    "Continue?"), parent=parent or self):
                return
            with self.tstore.lock:
                sub = self.tstore.add_sub(name or "Hola VPN", "hola://")
            self.tstore.save()
        elif name and name != "Hola":
            sub["name"] = name
            self.tstore.save()
        self.sub_update_async(sub["id"], self.sub_added_done)
        self.subs_refresh()
        return True

    def tor_add(self, name=None, parent=None):
        with self.tstore.lock:
            sub = next((s for s in self.tstore.data["subs"] if s["url"] == TOR_SUB_URL), None)
        if sub is None:
            if not messagebox.askokcancel("Tor", fa_text(
                    "Tor helps you get past filtering. It does NOT give the anonymity of the official Tor Browser, "
                    "it is slow, and it carries TCP only. Continue?"), parent=parent or self):
                return
            with self.tstore.lock:
                sub = self.tstore.add_sub(name or "Tor", TOR_SUB_URL)
            self.tstore.save()
        elif name and name != "Tor":
            sub["name"] = name
            self.tstore.save()
        self.sub_update_async(sub["id"], self.sub_added_done)
        self.subs_refresh()
        return True

    def opera_sub_accounts(self, sub, via_port=None):
        """thread پس‌زمینه. منطقه‌ها/کشورها از سرویس (Opera و Hola). «از طریق اکانت» = پروکسی هسته‌ی تست؛
        اگر مسیر مستقیم بسته باشد، خودکار از پشت سه اکانت سالم سریع‌تر امتحان می‌شود."""
        if sub["url"] == TOR_SUB_URL:                   # TO7: فهرست ثابت؛ شبکه لازم نیست
            if not tor_bundled():
                raise CoreError("sm-tor is not part of this build")
            regions = TOR_REGIONS if tor_geoip() else ("AUTO",)
            return [normalize_account({"name": f"Tor {r}", "protocol": "opera", "address": "tor",
                                       "port": 0, "path": f"tor:{r}"}) for r in regions]
        hola = sub["url"] == "hola://"

        def fetch(via):
            client = HolaClient(via=via) if hola else OperaClient(via=via)
            if not hola:
                client.register()
            return client.regions()

        errors = (OSError, CoreError, http.client.HTTPException)
        if via_port:                                    # RQ10b: از پشت راهی که «اتصال به هر قیمتی» پیدا کرده (_sel_lock دست فراخواننده)
            regions = fetch(via_port)
        elif sub.get("via", "direct") != "direct":
            with self._sel_lock:
                regions = fetch(urllib.parse.urlsplit(self.sub_proxy_url(sub)).port)
        else:
            try:
                regions = fetch(None)
            except errors as first:
                regions = None
                with self.tstore.lock:
                    good = sorted((a for a in self.tstore.accounts
                                   if a.get("protocol") not in ("opera", "psiphon") and (a.get("delay_ms") or 0) > 0),
                                  key=lambda a: a["delay_ms"])
                    ids = [(a["id"], a.get("name") or a.get("address")) for a in good[:3]]
                for aid, name in ids:
                    with self._sel_lock:
                        tags, _skipped, clash = self.test_core_ready(keep=True)
                        if aid not in tags:
                            continue
                        self._tcore_last = time.time()
                        clash.select("proxy-select", tags[aid])
                        try:
                            regions = fetch(self.tcore.session["mixed_port"])
                        except errors:
                            continue
                    sub["_via_now"] = name
                    break
                if regions is None:
                    raise first
        brand, path, host = (("Hola", "hola", "client.hola.org") if hola
                             else ("Opera", "opera", "api2.sec-tunnel.com"))
        return [normalize_account({"name": f"{brand} {r}", "protocol": "opera", "address": host,
                                   "port": 0, "path": f"{path}:{r}"}) for r in regions]

    FA_UI.setdefault("Tor", "تور")
    FA_UI.setdefault("Tor helps you get past filtering. It does NOT give the anonymity of the official Tor Browser, "
                     "it is slow, and it carries TCP only. Continue?",
                     "تور برای عبور از فیلتر است. ناشناسی مرورگر رسمی تور را نمی‌دهد، کند است و فقط TCP را عبور می‌دهد. "
                     "ادامه می‌دهید؟")

    FA_UI.setdefault("Hola VPN...", "وی‌پی‌ان هولا...")
    FA_UI.setdefault("This is an unofficial use of the Hola VPN service. The service provider can see your traffic. "
                     "Continue?",
                     "این استفاده‌ی غیررسمی از سرویس وی‌پی‌ان هولا است. ارائه‌دهنده‌ی سرویس ترافیک شما را می‌بیند. "
                     "ادامه می‌دهید؟")

    FA_UI.setdefault("Tor bridge", "پل تور")
    FA_UI.setdefault(
        'Only needed when Tor cannot connect directly from here. Paste one bridge line '
        '(for example from bridges.torproject.org, WebTunnel type); it is never written to the log.',
        'فقط وقتی لازم است که تور از همینجا مستقیم وصل نشود. یک خط پل '
        '(مثلا از bridges.torproject.org، نوع WebTunnel) بچسبانید؛ هرگز در لاگ نوشته نمی‌شود.')
    FA_UI.setdefault('Not a valid "Bridge webtunnel address:port FINGERPRINT url=https://..." line.',
                     'خط درست "Bridge webtunnel address:port FINGERPRINT url=https://..." نیست.')
    FA_UI.setdefault('Saved. Tor uses this bridge the next time it connects.',
                     'ذخیره شد. تور دفعه‌ی بعد از همین پل وصل می‌شود.')
    FA_UI.setdefault('Saved. Tor connects directly (no bridge).',
                     'ذخیره شد. تور مستقیم وصل می‌شود (بدون پل).')

    FA_UI.setdefault("Opera VPN...", "وی‌پی‌ان اپرا...")
    FA_UI.setdefault("This is an unofficial use of the Opera VPN service. The service provider can see your traffic. "
                     "Continue?",
                     "این استفاده‌ی غیررسمی از سرویس وی‌پی‌ان اپرا است. ارائه‌دهنده‌ی سرویس ترافیک شما را می‌بیند. "
                     "ادامه می‌دهید؟")
