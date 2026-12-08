"""Minimal PDF report writer (standard library only). Produces A4 documents with a title, sections and tables,
automatic page breaks, and "Page n of m" footers, using the built-in Helvetica fonts (no font files needed)."""
from datetime import date, datetime
from decimal import Decimal

PAGE_W, PAGE_H, MARGIN = 595, 842, 48
# Helvetica character widths (1/1000 em) for ASCII 32..126; used for alignment and wrapping.
_W = [278,278,355,556,556,889,667,191,333,333,389,584,278,333,278,278,556,556,556,556,556,556,556,556,556,556,278,278,584,584,584,556,
      1015,667,667,722,722,667,611,778,722,278,500,667,556,833,722,778,667,778,722,667,611,722,667,944,667,667,611,278,278,278,469,556,
      333,556,556,500,556,556,278,556,556,222,222,500,222,833,556,556,556,556,333,500,278,556,500,722,500,500,500,334,260,334,584]

def _clean(text):
    """Text as the cp1252 bytes the PDF font encoding expects; anything unsupported becomes '?'. Control characters are removed."""
    s = "".join(" " if ch in "\t\r\n" else ch for ch in str(text) if ch >= " " or ch in "\t\r\n")
    return s.encode("cp1252", "replace").decode("cp1252")

def _esc(text):
    return _clean(text).encode("cp1252", "replace").replace(b"\\", b"\\\\").replace(b"(", b"\\(").replace(b")", b"\\)")

def text_width(text, size, bold=False):
    w = sum(_W[ord(c) - 32] if 32 <= ord(c) <= 126 else 556 for c in _clean(text))
    return w * size / 1000 * (1.07 if bold else 1)

def wrap(text, size, max_width, bold=False):
    lines, line = [], ""
    for word in _clean(text).split(" "):
        while text_width(word, size, bold) > max_width and len(word) > 1:  # break a very long word
            k = len(word)
            while k > 1 and text_width(word[:k], size, bold) > max_width:
                k -= 1
            if line:
                lines.append(line); line = ""
            lines.append(word[:k]); word = word[k:]
        trial = (line + " " + word).strip()
        if line and text_width(trial, size, bold) > max_width:
            lines.append(line); line = word
        else:
            line = trial
    lines.append(line)
    return lines

def fmt(value):
    if value is None:
        return ""
    if isinstance(value, bool):
        return "Yes" if value else "No"
    if isinstance(value, Decimal):
        return "{:,.2f}".format(value)
    if isinstance(value, datetime):
        return value.strftime("%Y-%m-%d %H:%M")
    if isinstance(value, date):
        return value.isoformat()
    return str(value)

class _Doc:
    def __init__(self):
        self.pages, self.y = [], 0
        self.new_page()

    def new_page(self):
        self.pages.append([])
        self.y = PAGE_H - MARGIN

    def put(self, x, y, text, size=10, bold=False, align="l", grey=False):
        if align == "r":
            x -= text_width(text, size, bold)
        self.pages[-1].append(b"BT /%s %s Tf %s %.2f %.2f Td (%s) Tj ET" % (b"F2" if bold else b"F1", str(size).encode(), b"0.4 g" if grey else b"0 g", x, y, _esc(text)))

    def rule(self, y, width=0.5):
        self.pages[-1].append(b"%s w %.2f %.2f m %.2f %.2f l S" % (str(width).encode(), MARGIN, y, PAGE_W - MARGIN, y))

    def need(self, height):
        if self.y - height < MARGIN + 24:
            self.new_page()

def build_pdf(title, subtitle, sections):
    """sections: [{"heading": str, "headers": [str]|None, "rows": [[value]], "bold_last_row": bool, "note": str}]. Returns bytes."""
    d = _Doc()
    d.put(MARGIN, d.y, title, 18, True); d.y -= 20
    for line in wrap(subtitle, 9, PAGE_W - 2 * MARGIN):
        d.put(MARGIN, d.y, line, 9, grey=True); d.y -= 12
    d.y -= 8
    inner = PAGE_W - 2 * MARGIN
    for sec in sections:
        d.need(60)
        if sec.get("heading"):
            d.put(MARGIN, d.y, sec["heading"], 12, True); d.y -= 6; d.rule(d.y); d.y -= 14
        rows = [[fmt(v) for v in r] for r in sec.get("rows", [])]
        headers = sec.get("headers")
        ncol = len(headers) if headers else (len(rows[0]) if rows else 1)
        if ncol > 1:
            num_w = max(60, min(110, inner / ncol))
            first_w = inner - num_w * (ncol - 1)
        else:
            first_w = inner
            num_w = 0
        right_edges = [MARGIN + first_w + num_w * (i + 1) for i in range(ncol - 1)]
        def draw_row(cells, bold=False, grey=False):
            lines = wrap(cells[0], 10, first_w - 6, bold) if cells else [""]
            h = 13 * len(lines)
            d.need(h + 4)
            for i, ln in enumerate(lines):
                d.put(MARGIN, d.y - 13 * i, ln, 10, bold, grey=grey)
            for i, cell in enumerate(cells[1:ncol]):
                d.put(right_edges[i], d.y, cell[:40], 10, bold, "r", grey)
            d.y -= h + 2
        if headers:
            d.need(30)
            draw_row([_clean(h) for h in headers], True)
            d.rule(d.y + 8); d.y -= 4
        if not rows:
            d.put(MARGIN, d.y, "Nothing to show.", 10, grey=True); d.y -= 14
        for i, r in enumerate(rows):
            draw_row(r + [""] * (ncol - len(r)), bold=bool(sec.get("bold_last_row")) and i == len(rows) - 1)
        if sec.get("note"):
            for line in wrap(sec["note"], 8, inner):
                d.need(12); d.put(MARGIN, d.y, line, 8, grey=True); d.y -= 11
        d.y -= 12
    total = len(d.pages)
    for n, page in enumerate(d.pages, 1):
        page.append(b"BT /F1 8 Tf 0.4 g %.2f 28 Td (%s) Tj ET" % (MARGIN, _esc("Generated by SmartStock")))
        label = "Page %d of %d" % (n, total)
        page.append(b"BT /F1 8 Tf 0.4 g %.2f 28 Td (%s) Tj ET" % (PAGE_W - MARGIN - text_width(label, 8), _esc(label)))
    objs = [b"<< /Type /Catalog /Pages 2 0 R >>", None,
            b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>",
            b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Bold /Encoding /WinAnsiEncoding >>"]
    kids = []
    for page in d.pages:
        stream = b"\n".join(page)
        objs.append(b"<< /Length %d >>\nstream\n%s\nendstream" % (len(stream), stream))
        content_id = len(objs)
        objs.append(b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 %d %d] /Resources << /Font << /F1 3 0 R /F2 4 0 R >> >> /Contents %d 0 R >>" % (PAGE_W, PAGE_H, content_id))
        kids.append(len(objs))
    objs[1] = b"<< /Type /Pages /Count %d /Kids [%s] >>" % (len(kids), b" ".join(b"%d 0 R" % k for k in kids))
    out, offsets = bytearray(b"%PDF-1.4\n"), []
    for i, body in enumerate(objs, 1):
        offsets.append(len(out))
        out += b"%d 0 obj\n%s\nendobj\n" % (i, body)
    xref = len(out)
    out += b"xref\n0 %d\n0000000000 65535 f \n" % (len(objs) + 1)
    for off in offsets:
        out += b"%010d 00000 n \n" % off
    out += b"trailer\n<< /Size %d /Root 1 0 R >>\nstartxref\n%d\n%%%%EOF\n" % (len(objs) + 1, xref)
    return bytes(out)
