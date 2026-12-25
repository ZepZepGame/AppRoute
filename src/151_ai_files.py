# ---------------------------------------------------------------------------
# NA3: متن فایل‌ها برای پیوست چت (Word / Excel / PowerPoint با کتابخانه‌ی استاندارد؛ PDF با pypdf اگر باشد)
# روتر پیش‌فرض مسیر آپلود فایل ندارد؛ پس متن فایل داخل خود پیام فرستاده می‌شود. توابع بدون UI.
# ---------------------------------------------------------------------------
AI_DOC_EXT = (".docx", ".xlsx", ".pptx", ".pdf")
AI_DOC_MAX_BYTES = 10 * 1024 * 1024
AI_DOC_MAX_CHARS = 60000
AI_ATTACH_MAX = 5


def _ai_xml_lines(data, para, text):
    """هر عنصر para یک خط؛ متنِ عنصرهای text داخلش (نام‌ها بدون namespace)."""
    import xml.etree.ElementTree as ET
    out = []
    for node in ET.fromstring(data).iter():
        if node.tag.rsplit("}", 1)[-1] == para:
            line = "".join(t.text or "" for t in node.iter() if t.tag.rsplit("}", 1)[-1] == text)
            if line.strip():
                out.append(line)
    return out


def _ai_office_text(path, ext):
    import zipfile
    with zipfile.ZipFile(path) as z:
        if sum(i.file_size for i in z.infolist() if i.filename.endswith(".xml")) > 60 * 1024 * 1024:
            raise ValueError("too large")                        # zip bomb
        names = z.namelist()

        def numbered(prefix):
            found = [n for n in names if n.startswith(prefix) and n.endswith(".xml")]
            return sorted(found, key=lambda n: int("".join(c for c in n[len(prefix):-4] if c.isdigit()) or 0))
        if ext == ".docx":
            return "\n".join(_ai_xml_lines(z.read("word/document.xml"), "p", "t"))
        if ext == ".pptx":
            return "\n\n".join("\n".join(_ai_xml_lines(z.read(n), "p", "t")) for n in numbered("ppt/slides/slide"))
        import xml.etree.ElementTree as ET

        def tag(node):
            return node.tag.rsplit("}", 1)[-1]
        shared = []
        if "xl/sharedStrings.xml" in names:
            for si in ET.fromstring(z.read("xl/sharedStrings.xml")):
                shared.append("".join(t.text or "" for t in si.iter() if tag(t) == "t"))
        sheets = []
        for name in numbered("xl/worksheets/sheet"):
            rows = []
            for row in (r for r in ET.fromstring(z.read(name)).iter() if tag(r) == "row"):
                cells = []
                for c in row:
                    kind = c.get("t")
                    if kind == "inlineStr":
                        val = "".join(t.text or "" for t in c.iter() if tag(t) == "t")
                    else:
                        val = next((v.text or "" for v in c if tag(v) == "v"), "")
                        if kind == "s" and val.isdigit() and int(val) < len(shared):
                            val = shared[int(val)]
                    cells.append(val)
                if any(cells):
                    rows.append("\t".join(cells))
            sheets.append("\n".join(rows))
        return "\n\n".join(sheets)


def _ai_pdf_text(path):
    from pypdf import PdfReader                                  # نبودن -> ImportError (پیام جدا)
    parts, size = [], 0
    for page in PdfReader(path).pages:
        parts.append(page.extract_text() or "")
        size += len(parts[-1])
        if size >= AI_DOC_MAX_CHARS:
            break
    return "\n".join(parts)


def ai_doc_text(path):
    """متن فایل Word/Excel/PowerPoint/PDF. خطا: ImportError (بدون pypdf)؛ ValueError (خراب/بزرگ/بدون متن)."""
    ext = os.path.splitext(path)[1].lower()
    if os.path.getsize(path) > AI_DOC_MAX_BYTES:
        raise ValueError("too large")
    try:
        text = _ai_pdf_text(path) if ext == ".pdf" else _ai_office_text(path, ext)
    except (ImportError, OSError, ValueError):
        raise
    except Exception as e:                                       # فایل خراب یا رمزدار
        raise ValueError(type(e).__name__)
    if not text.strip():
        raise ValueError("no text")                              # مثلا PDF اسکن‌شده
    return text[:AI_DOC_MAX_CHARS]


