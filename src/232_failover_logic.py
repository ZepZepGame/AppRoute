# ---------- 9C.7: فیلاور (منطق خالص بدون UI) ----------
FAILOVER_DEFAULTS = {"failover_on": False, "failover_m": 3, "failover_interval_s": 20,
                     "failover_back_n": 5, "failover_dwell_s": 300}
DEFAULT_SETTINGS.update(FAILOVER_DEFAULTS)
FO_MAX_PROBE = 6          # حداکثر چند پشتیبان در هر بار سوییچ تست می‌شوند (گروه 300 عضوی را معطل نکند)


def failover_cfg(settings):
    """تنظیمات app -> مقدارهای کلمپ‌شده."""
    def num(key, lo, hi):
        try:
            v = int(settings.get(key, FAILOVER_DEFAULTS[key]))
        except (TypeError, ValueError):
            v = FAILOVER_DEFAULTS[key]
        return max(lo, min(hi, v))
    return {"on": bool(settings.get("failover_on")), "m": num("failover_m", 1, 20),
            "interval": num("failover_interval_s", 5, 600), "back_n": num("failover_back_n", 1, 50),
            "dwell": num("failover_dwell_s", 30, 86400)}


def failover_state(primary, now):
    return {"primary": primary, "active": primary, "fails": 0, "since": now, "back_ok": 0, "warned": False}


def failover_step(st, pool, probe, cfg, now):
    """یک دور پایش یک گروه. pool[0] = primary. probe(id) -> میلی‌ثانیه (0 = خراب). st تغییر می‌کند.
    -> رویدادها: ("down"|"alldown"|"recovered", id, None) | ("switch"|"revert", از, به)
    cfg["on"] خاموش = فقط هشدار (switch/revert نمی‌شود).
    hysteresis: سوییچ فقط بعد از M شکست پشت‌سرهم؛ برگشت به primary فقط بعد از dwell ثانیه و back_n موفقیت پشت‌سرهم."""
    ev = []
    if not pool:
        return ev
    primary = pool[0]
    if st.get("primary") != primary or st.get("active") not in pool:
        st.clear()
        st.update(failover_state(primary, now))
    act = st["active"]
    if probe(act) > 0:
        if st["warned"]:
            ev.append(("recovered", act, None))
        st["fails"], st["warned"] = 0, False
    else:
        st["fails"] += 1
        if st["fails"] >= cfg["m"]:
            if not cfg["on"]:
                if not st["warned"]:
                    st["warned"] = True
                    ev.append(("down", act, None))
            else:
                best, tried = None, 0
                for cand in pool:
                    if cand == act:
                        continue
                    if tried >= FO_MAX_PROBE:
                        break
                    tried += 1
                    ms = probe(cand)
                    if ms > 0 and (best is None or ms < best[1]):
                        best = (cand, ms)
                if best:
                    ev.append(("switch", act, best[0]))
                    st.update(active=best[0], since=now, fails=0, back_ok=0, warned=False)
                    return ev
                if not st["warned"]:
                    st["warned"] = True
                    ev.append(("alldown", act, None))
    if cfg["on"] and st["active"] != primary and now - st["since"] >= cfg["dwell"]:
        if probe(primary) > 0:
            st["back_ok"] += 1
            if st["back_ok"] >= cfg["back_n"]:
                ev.append(("revert", st["active"], primary))
                st.update(active=primary, since=now, fails=0, back_ok=0, warned=False)
        else:
            st["back_ok"] = 0
    return ev


