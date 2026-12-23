# ---------- EN6: English for module-level Persian constants (fa stays in the original constants) ----------
EN_RULE_HELP = {
    "domain": "Exact domain, e.g. example.com",
    "domain_suffix": "Domain suffix (subdomains too), e.g. example.com or *.example.com",
    "domain_keyword": "Any domain that contains this word",
    "domain_regex": "Regex on the domain (commas not allowed; several = one per line)",
    "ip_cidr": "IP or CIDR, e.g. 8.8.8.8 or 10.0.0.0/8",
    "port": "Port numbers, e.g. 443, 80",
    "rule_set": "tag of a rule-set from the Rule sets tab",
}
EN_FIELD_LABELS = {
    "firstName": "First name", "lastName": "Last name", "fullName": "Full name", "email": "Email",
    "phone": "Mobile number", "username": "Username", "nationalId": "National ID", "birthdate": "Date of birth",
    "country": "Country", "state": "State / province", "city": "City", "postalCode": "Postal code",
    "company": "Company / organization", "jobTitle": "Job title", "website": "Website", "address": "Full address",
}
EN_HINT = ("() in a question is replaced with the selected text (or \"attached image\"); without () the text goes "
           "at the end. Button None means the question is only picked from the panel list.")
EN_AI_DEFAULTS = {
    "q1": ("Plain explanation", "Explain this text to me in fluent Persian: ()"),
    "q2": ("Translate", "Translate this text into Persian: ()"),
    "q_ocr": ("Typed text of the image", "I want the typed text of this image"),
}


def rule_help(kind):
    if get_lang() == "en":
        return EN_RULE_HELP.get(kind, "")
    return RULE_TYPE_HELP.get(kind, "")


def field_label(key, fa):
    return EN_FIELD_LABELS.get(key, fa) if get_lang() == "en" else fa


def hint_text(fa):
    return EN_HINT if get_lang() == "en" else fa


def ai_localize(data):
    """Swap untouched default questions between fa and en; anything the user edited is left alone."""
    if not isinstance(data, dict):
        return data
    base = {q["id"]: q for q in AI_QUESTIONS}
    en_mode = get_lang() == "en"
    for q in data.get("questions") or []:
        if not isinstance(q, dict) or q.get("id") not in EN_AI_DEFAULTS:
            continue
        for field, en in zip(("name", "text"), EN_AI_DEFAULTS[q["id"]]):
            fa = base[q["id"]][field]
            old, new = (fa, en) if en_mode else (en, fa)
            if q.get(field) == old:
                q[field] = new
    return data
