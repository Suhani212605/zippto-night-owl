"""Write a list of simple blocks to both Markdown and PDF, so the two never differ.

Blocks: ("h1", text), ("h2", text), ("p", text), ("bullets", [text]),
("table", [[header...], [row...]]), ("code", text), ("image", path), ("break",)
"""
from xml.sax.saxutils import escape

import matplotlib
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.lib.utils import ImageReader
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (Image, PageBreak, Paragraph, Preformatted, SimpleDocTemplate,
                                Spacer, Table, TableStyle)

# DejaVu ships with matplotlib and includes the rupee sign, so this works on any machine
FONT_DIR = matplotlib.get_data_path() + "/fonts/ttf/"
for name, file in [("Body", "DejaVuSans.ttf"), ("Bold", "DejaVuSans-Bold.ttf"), ("Mono", "DejaVuSansMono.ttf")]:
    pdfmetrics.registerFont(TTFont(name, FONT_DIR + file))
pdfmetrics.registerFontFamily("Body", normal="Body", bold="Bold", italic="Body", boldItalic="Bold")


def _bold(text):
    parts = escape(text).split("**")
    return "".join(f"<b>{p}</b>" if i % 2 else p for i, p in enumerate(parts))


def _column_widths(rows, total, size):
    """Give every column room for its longest word, then share the rest by text length."""
    columns = range(len(rows[0]))
    need = [max(pdfmetrics.stringWidth(word, "Bold" if n == 0 else "Body", size)
                for n, row in enumerate(rows) for word in str(row[i]).replace("**", "").split() or [""]) + 13
            for i in columns]
    weight = [min(max(len(str(r[i])) for r in rows), 45) + 4 for i in columns]
    want = [total * w / sum(weight) for w in weight]
    spare = total - sum(need)
    if spare <= 0:
        return [total * n / sum(need) for n in need]
    extra = [max(w - n, 0) for w, n in zip(want, need)]
    return [n + spare * (e / sum(extra) if sum(extra) else 1 / len(need)) for n, e in zip(need, extra)]


def to_markdown(blocks, path):
    out = []
    for kind, *args in blocks:
        value = args[0] if args else None
        if kind in ("h1", "h2"):
            out.append("#" * int(kind[1]) + " " + value)
        elif kind == "p":
            out.append(value)
        elif kind == "bullets":
            out.append("\n".join(f"- {v}" for v in value))
        elif kind == "table":
            rows = [[str(c).replace("|", "\\|").replace("\n", " ") for c in row] for row in value]
            lines = ["| " + " | ".join(rows[0]) + " |", "|" + "---|" * len(rows[0])]
            lines += ["| " + " | ".join(r) + " |" for r in rows[1:]]
            out.append("\n".join(lines))
        elif kind == "code":
            out.append(f"```{args[1] if len(args) > 1 else ''}\n{value}\n```")
        elif kind == "image":
            out.append(f"![chart](figures/{value.name})")
    path.write_text("\n\n".join(out) + "\n")


def to_pdf(blocks, path, size=9.5, margin=17 * mm, title=None):
    width = A4[0] - 2 * margin
    base = ParagraphStyle("p", fontName="Body", fontSize=size, leading=size * 1.38, spaceAfter=size * 0.45)
    styles = {
        "p": base,
        "h1": ParagraphStyle("h1", base, fontName="Bold", fontSize=size + 6, leading=(size + 6) * 1.25, spaceAfter=5),
        "h2": ParagraphStyle("h2", base, fontName="Bold", fontSize=size + 1.5, leading=(size + 1.5) * 1.3,
                             spaceBefore=size * 0.6, spaceAfter=3, keepWithNext=1),
        "bullet": ParagraphStyle("b", base, leftIndent=10, bulletIndent=1, spaceAfter=2),
        "cell": ParagraphStyle("c", base, fontSize=size - 1, leading=(size - 1) * 1.25, spaceAfter=0),
        "code": ParagraphStyle("code", fontName="Mono", fontSize=size - 2, leading=(size - 2) * 1.3,
                               backColor=colors.HexColor("#f4f4f4"), borderPadding=5, spaceBefore=4, spaceAfter=9),
    }
    story = []
    for kind, *args in blocks:
        value = args[0] if args else None
        if kind in ("h1", "h2", "p"):
            story.append(Paragraph(_bold(value), styles[kind]))
        elif kind == "bullets":
            story += [Paragraph(_bold(v), styles["bullet"], bulletText="•") for v in value]
            story.append(Spacer(1, 3))
        elif kind == "table":
            widths = _column_widths(value, width, size - 1)
            cells = [[Paragraph(_bold(f"**{c}**" if i == 0 else str(c)), styles["cell"]) for c in row]
                     for i, row in enumerate(value)]
            table = Table(cells, colWidths=widths, repeatRows=1)
            table.setStyle(TableStyle([
                ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#d9d9d9")),
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#eef3fa")),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("TOPPADDING", (0, 0), (-1, -1), 2), ("BOTTOMPADDING", (0, 0), (-1, -1), 3)]))
            story += [table, Spacer(1, 7)]
        elif kind == "code":
            story.append(Preformatted(value, styles["code"], maxLineLength=105, newLineChars=""))
        elif kind == "image":
            w, h = ImageReader(str(value)).getSize()
            story.append(Image(str(value), width=width, height=width * h / w))
        elif kind == "break":
            story.append(PageBreak())
    SimpleDocTemplate(str(path), pagesize=A4, leftMargin=margin, rightMargin=margin, topMargin=margin,
                      bottomMargin=margin, title=title or path.stem, author="Zippto Night Owl project").build(story)
