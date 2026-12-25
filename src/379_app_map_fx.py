    # ---------- MP15: تنظیمات «نقشه» (Settings > General) ----------
    def mapfx_settings(self, f):
        lf = self.settings_box(f, "Map")
        items = (("map_anim", "Animate connection lines"), ("map_icons", "App icon moving on the line"),
                 ("map_width", "Line width follows speed"), ("map_card", "Speed card in the corner"))
        got = {}

        def put(key, value):
            self.settings[key] = value
            self.save_soon()
        for key, label in items:
            v = got[key] = tk.BooleanVar(value=bool(self.settings.get(key, True)))
            ttk.Checkbutton(lf, text=label, variable=v,
                            command=lambda k=key, v=v: put(k, bool(v.get()))).pack(anchor="w")
        row = ttk.Frame(lf)
        row.pack(anchor="w", pady=(4, 0))
        ttk.Label(row, text="Frame rate").pack(side="left", padx=(0, 8))
        fps = tk.StringVar(value="low" if self.settings.get("map_fps") == "low" else "normal")
        for code, name in (("low", "Low"), ("normal", "Normal")):
            ttk.Radiobutton(row, text=name, value=code, variable=fps,
                            command=lambda: put("map_fps", fps.get())).pack(side="left", padx=4)

        def light():
            for key, v in got.items():
                v.set(False)
                put(key, False)
            fps.set("low")
            put("map_fps", "low")
        ttk.Button(lf, text="Light mode (all off)", command=light).pack(anchor="w", pady=(6, 0))


