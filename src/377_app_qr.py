    # ---------- QR1: وارد کردن و نمایش کیوآر ----------
    def qr_warn(self, text):
        messagebox.showwarning("QR code", fa_text(text), parent=self)

    def qr_auto(self):
        """SZ2: یک گزینه: عکس کلیپ‌بورد، بعد صفحه، بعد فایل."""
        if qr_reader() is None:
            return self.qr_warn("The QR code tool is not included in this build.")
        try:
            img = clipboard_image()
        except (OSError, AttributeError):
            img = None

        def screen():
            self.qr_from_screen(miss=self.qr_from_file)
        if img is None:
            return screen()
        self.qr_scan(img, miss=screen)

    def qr_from_file(self):
        if qr_reader() is None:
            return self.qr_warn("The QR code tool is not included in this build.")
        path = filedialog.askopenfilename(parent=self, filetypes=[(fa_text("Images"), "*.png *.jpg *.jpeg *.bmp *.gif"),
                                                                   ("All", "*.*")])
        if not path:
            return
        try:
            img = qr_load_image(path)
        except (OSError, AttributeError):
            img = None
        if img is None:
            return self.qr_warn("This image could not be opened.")
        self.qr_scan(img)

    def qr_from_clipboard(self):
        if qr_reader() is None:
            return self.qr_warn("The QR code tool is not included in this build.")
        try:
            img = clipboard_image()
        except (OSError, AttributeError):
            img = None
        if img is None:
            return self.qr_warn("There is no image in the clipboard.")
        self.qr_scan(img)

    def qr_from_screen(self, miss=None):
        """پنجره‌ی برنامه یک لحظه کنار می‌رود تا کیوآر پشت آن دیده شود."""
        if qr_reader() is None:
            return self.qr_warn("The QR code tool is not included in this build.")
        shown = self.state() != "withdrawn"
        if shown:
            self.withdraw()

        def grab():
            try:
                with dpi_aware():
                    _x, _y, w, h, bgra = grab_screen()
                img = (w, h, bgra)
            except (OSError, AttributeError):
                img = None
            finally:
                if shown:
                    self.deiconify()
            if img is None:
                return miss() if miss else self.qr_warn("Could not read the QR code.")
            self.qr_scan(img, miss=miss)
        self.after(400, grab)

    def qr_scan(self, img, miss=None):
        self.tun_status.config(text=fa_text("Reading the QR code..."))

        def done(ok, res):
            self.tun_status.config(text="")
            if not ok:
                self.log(f"qr: read failed: {type(res).__name__}")
                return self.qr_warn("Could not read the QR code.")
            if not res:
                return miss() if miss else self.qr_warn("No QR code was found.")
            self.qr_import(res)
        self.run_bg(lambda: qr_decode(*img), done)

    def qr_import(self, texts):
        rest = []
        for text in texts:
            if not qr_is_sub_url(text):
                rest.append(text)
                continue
            if not messagebox.askyesno("QR code", fa_text("The QR code holds a subscription address. Add it?"), parent=self):
                continue
            url = text.strip()
            sub = next((s for s in self.tstore.data["subs"] if s["url"] == url), None)
            if not sub:
                sub = self.tstore.add_sub(urllib.parse.urlsplit(url).hostname or "Subscription", url)
                self.tstore.save()
            self.tun_status.config(text=fa_text("Downloading..."))
            self.sub_update_async(sub["id"], self.sub_added_done)
        if not rest:
            return
        added = skipped = errors = 0
        plain = []
        for text in rest:
            if not is_wireguard_conf(text):
                plain.append(text)
                continue
            try:
                a, s, _r = self.tstore.add_accounts([parse_wireguard_conf(text, "WireGuard")], "skip")
                added, skipped = added + a, skipped + s
                self.tstore.save()
            except Exception as e:                      # متن خطا ممکن است کلید داشته باشد
                self.log(f"qr: wireguard import failed: {type(e).__name__}")
                errors += 1
        if plain:
            a, s, _r, errs = self.tunnel_import_text("\n".join(plain))
            added, skipped, errors = added + a, skipped + s, errors + len(errs)
        if not added and not skipped:
            return self.qr_warn("No account was found in the QR code.")
        self.acc_done(fa_text("Import: +{0}, duplicates {1}, errors {2}").format(added, skipped, errors), save=False)

    def qr_show(self):
        sel = self.acc_selected()
        if not sel:
            self.tun_status.config(text=fa_text("Select an account in the table first."))
            return "break"
        acc = sel[0]
        try:
            made = qr_ppm(account_to_link(acc))
        except Exception as e:                           # متن خطا ممکن است لینک را داشته باشد
            self.log(f"qr: make failed: {type(e).__name__}")
            self.qr_warn("A QR code cannot be made for this account.")
            return "break"
        if made is None:
            self.qr_warn("The QR code tool is not included in this build.")
            return "break"
        dlg = tk.Toplevel(self)
        dlg.title("QR code")
        dlg.transient(self)
        frm = ttk.Frame(dlg, padding=12)
        frm.pack(fill="both", expand=True)
        ttk.Label(frm, text=str(acc.get("name") or acc.get("address") or "")).pack()
        dlg.qr_photo = tk.PhotoImage(master=dlg, data=made[0], format="PPM")      # مرجع نگه داشته شود
        tk.Label(frm, image=dlg.qr_photo, borderwidth=0).pack(pady=8)
        ttk.Label(frm, text=fa_text("Scan it with the phone app. Anyone who sees this code can use the account."),
                  wraplength=made[1], justify="center").pack()
        ttk.Button(frm, text="Close", command=dlg.destroy).pack(pady=(8, 0))
        dlg.bind("<Escape>", lambda e: dlg.destroy())
        self._center(dlg)
        self._modal(dlg)
        return "break"


