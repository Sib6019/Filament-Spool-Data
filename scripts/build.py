"""Check the lists, then rebuild README.md, the web page and the two PDFs from them.

    python scripts/build.py          rebuild everything
    python scripts/build.py --check  only check the lists
"""
import html
import re
import sys
from datetime import date

from common import ROOT, check

SOURCES = [
    ("MF", "Manufacturer"), ("OS", "OnlySpoolz.com, measured with calipers"),
    ("TH", "Thrinter / MatterHackers database"), ("ID", "iDig3Dprinting.co.uk"),
    ("3J", "3DJake AMS guide"), ("MH", "MatterHackers knowledge base"),
    ("CM", "Community measurement"), ("SDB", "SpoolmanDB, empty weight only"),
    ("EST", "Estimate based on a typical spool, not confirmed"), ("AM, PR", "Not explained in the original list"),
]
REPO = "https://github.com/Sib6019/Filament-Spool-Data"
SITE = "https://sib6019.github.io/Filament-Spool-Data/"
UNKNOWN = "Not confirmed"
BASED = "Country is where the brand is based. The filament itself may be made somewhere else."
SPOOL_HEAD = ["Brand", "Product", "Filament", "OD mm", "ID mm", "Width mm", "Empty g", "Spool", "Source"]
SPOOL_KEYS = ["brand", "product", "filament_weight", "od_mm", "id_mm", "width_mm", "empty_g", "spool_material", "source"]
FIT_HEAD = ["System", "OD mm", "Width mm", "Hub (ID) notes", "Cardboard spools"]
QUICK_HEAD = ["Category", "OD", "ID", "Notes"]
RAISED = str.maketrans("⁰¹²³⁴⁵⁶⁷⁸⁹⁻", "0123456789-")


def by_country(data):
    out = []
    for c in data["countries"]:
        brands = [m for m in data["manufacturers"] if m["country"] == c["country"]]
        out.append((c, brands, max(int(c["estimated_brands"] or 0), len(brands))))
    return sorted(out, key=lambda x: (x[0]["country"] == UNKNOWN, -x[2], x[0]["country"]))


def country_count(data):
    return sum(c["country"] != UNKNOWN for c in data["countries"])


def md(text):
    """Make any text safe to show inside a Markdown table cell."""
    text = html.escape(text or "—", quote=False)
    return re.sub(r"([\\`*_\[\]|~@#:])", lambda m: f"&#{ord(m[1])};", text)


def md_table(head, rows):
    lines = ["| " + " | ".join(head) + " |", "|" + "---|" * len(head)]
    lines += ["| " + " | ".join(md(c) for c in row) + " |" for row in rows]
    return "\n".join(lines)


def spools_by_letter(data):
    """The spool table in A to Z pieces, because GitHub cannot keep a table heading in view."""
    groups = {}
    for s in data["spools"]:
        first = s["brand"][0].upper()
        groups.setdefault(first if "A" <= first <= "Z" else "0-9", []).append([s[k] for k in SPOOL_KEYS])
    jump = " · ".join(f"[{g}](#spools-{g.lower()})" for g in groups)
    return jump + "\n\n" + "\n\n".join(
        f"### Spools {g}\n\n{md_table(SPOOL_HEAD, rows)}" for g, rows in groups.items())


def web_page(data, updated):
    esc = lambda text: html.escape(text or "—")

    def table(heads, rows, wide=()):
        kind = lambda i: "w" if heads[i] in wide else "n"
        head = "".join(f'<th scope="col">{esc(h)}</th>' for h in heads)
        body = "\n".join(
            f'<tr><th scope="row">{esc(r[0])}</th>'
            + "".join(f'<td class="{kind(i)}">{esc(c)}</td>' for i, c in enumerate(r[1:], 1)) + "</tr>" for r in rows)
        return f"<table><thead><tr>{head}</tr></thead><tbody>\n{body}\n</tbody></table>"

    parts = {
        "SUMMARY": f"{len(data['manufacturers'])} brands · {country_count(data)} countries · "
                   f"{len(data['spools'])} spool sizes · updated {updated}",
        "REPO": REPO,
        "SPOOLS": table(SPOOL_HEAD + ["Notes"], [[s[k] for k in SPOOL_KEYS + ["notes"]] for s in data["spools"]], ["Notes"]),
        "MAKERS": table(["Brand", "Country", "Notes"],
                        [[m["brand"], m["country"], m["notes"]] for m in data["manufacturers"]], ["Notes"])
                  + f'<div class="about">{BASED}</div>',
        "FITS": table(FIT_HEAD, [list(r.values()) for r in data["fit_limits"]], ["Hub (ID) notes"]),
        "QUICK": table(QUICK_HEAD, [list(r.values()) for r in data["quick_reference"]], ["Notes"]),
        "ABOUT": "OD is the outside diameter and ID is the hub hole. ~ means an estimate. A dash means not published or not "
                 "measured. Measure your spool before relying on a tight fit. Source codes: "
                 + esc("; ".join(f"{k} = {v}" for k, v in SOURCES)) + ".",
    }
    page = (ROOT / "scripts" / "page.html").read_text(encoding="utf-8")
    return re.sub(r"__([A-Z]+)__", lambda m: parts[m[1]], page)


def readme(data, updated):
    makers = [[c["country"], str(n), ", ".join(m["brand"] for m in brands), c["facts"]]
              for c, brands, n in by_country(data)]
    # Repeat the headings every few countries, because GitHub cannot keep them in view.
    maker_tables = "\n\n".join(md_table(["Country", "Known", "Brands listed", "Notes"], makers[i:i + 6])
                               for i in range(0, len(makers), 6))
    return f"""# Filament Reference

Who makes 3D printer filament, where they are, and what size their spools are.

**{len(data['manufacturers'])} brands · {country_count(data)} countries · {len(data['spools'])} spool sizes · updated {updated}**

**Easiest to read:** [open the web page]({SITE}). The headings stay in view as you scroll, and you can search.

**Download:** [Manufacturers (PDF)](pdf/filament-manufacturers.pdf) · [Spool sizes (PDF)](pdf/filament-spool-sizes.pdf) · [Spreadsheet files](data)

**Missing or wrong?** [Suggest a change](../../issues/new?template=suggestion.yml). You need a free GitHub account. Please include a website link so the information can be checked. Nothing changes until it is approved.

**Jump to:** [What fits](#what-fits) · [Manufacturers](#manufacturers) · [Spool sizes](#spool-sizes) · [About the numbers](#about-the-numbers)

## What fits

{md_table(FIT_HEAD, [list(r.values()) for r in data['fit_limits']])}

{md_table(QUICK_HEAD, [list(r.values()) for r in data['quick_reference']])}

## Manufacturers

"Known" is an estimate of how many brands each country has. Not all of them are named here. {BASED}

{maker_tables}

## Spool sizes

OD is the outside diameter. ID is the hub hole. Notes for each spool are in the PDF and the spreadsheet file.

{spools_by_letter(data)}

## About the numbers

- `~` means an estimate. `—` means not published or not measured.
- Sizes can change between production runs, so measure your spool before relying on a tight fit.
- Prices and company details in the notes were gathered in 2026 and may be out of date.
- Source codes: {"; ".join(f"**{k}** {v}" for k, v in SOURCES)}.

This page, the web page and the PDFs are rebuilt from the files in [data](data). Edit those, not this page.
"""


def pdfs(data, updated, root):
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import landscape, letter
    from reportlab.lib.styles import ParagraphStyle
    from reportlab.platypus import LongTable, Paragraph, SimpleDocTemplate, Spacer, TableStyle

    navy, blue = colors.HexColor("#1a1a2e"), colors.HexColor("#4361ee")
    cell = ParagraphStyle("cell", fontName="Helvetica", fontSize=7, leading=8.6)
    head = ParagraphStyle("head", parent=cell, fontName="Helvetica-Bold", textColor=colors.white)
    title = ParagraphStyle("title", fontName="Helvetica-Bold", fontSize=16, leading=20, textColor=navy)
    h2 = ParagraphStyle("h2", fontName="Helvetica-Bold", fontSize=11, leading=15, textColor=blue, spaceBefore=10, spaceAfter=4)

    def para(text, style=cell):
        text = (text or "—").replace("Ω", "ohm").replace("₂", "2")
        # The PDF fonts have no raised digits, so mark them here and draw them as superscripts.
        text = re.sub("[⁰¹²³⁴⁵⁶⁷⁸⁹⁻]+", lambda m: "\x01" + m[0].translate(RAISED) + "\x02", text)
        # The PDF fonts only cover Western European characters.
        text = text.encode("cp1252", "replace").decode("cp1252")
        text = html.escape(text, quote=False)
        return Paragraph(text.replace("\x01", "<super>").replace("\x02", "</super>"), style)

    def table(heads, rows, widths):
        t = LongTable([[para(h, head) for h in heads]] + [[para(c) for c in r] for r in rows],
                      colWidths=widths, repeatRows=1)
        t.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), navy),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f1f4ff")]),
            ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#cccccc")),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("TOPPADDING", (0, 0), (-1, -1), 2.5), ("BOTTOMPADDING", (0, 0), (-1, -1), 2.5),
            ("LEFTPADDING", (0, 0), (-1, -1), 4), ("RIGHTPADDING", (0, 0), (-1, -1), 4),
        ]))
        return t

    def make(name, heading, parts):
        def footer(canvas, doc):
            canvas.setFont("Helvetica", 7)
            canvas.setFillColor(colors.HexColor("#555555"))
            canvas.drawString(36, 22, f"{heading} | Updated {updated}")
            canvas.drawRightString(doc.pagesize[0] - 36, 22, f"Page {doc.page}")
        doc = SimpleDocTemplate(str(root / "pdf" / name), pagesize=landscape(letter), title=heading,
                                author="Filament Reference", leftMargin=36, rightMargin=36,
                                topMargin=36, bottomMargin=40, invariant=1)
        story = [Paragraph(heading, title), para(f"Updated {updated}"), Spacer(1, 6)]
        doc.build(story + parts, onFirstPage=footer, onLaterPages=footer)

    (root / "pdf").mkdir(exist_ok=True)
    grouped = by_country(data)
    make("filament-manufacturers.pdf", "3D Printer Filament Manufacturers", [
        para(BASED),
        Paragraph("By country", h2),
        table(["Country", "Code", "Known", "Brands listed", "Notes"],
              [[c["country"], c["iso"], str(n), ", ".join(m["brand"] for m in b), c["facts"]] for c, b, n in grouped],
              [80, 32, 38, 300, 270]),
        Paragraph("Every brand, A to Z", h2),
        table(["Brand", "Country", "Notes"],
              [[m["brand"], m["country"], m["notes"]] for m in data["manufacturers"]], [180, 110, 430]),
    ])
    make("filament-spool-sizes.pdf", "3D Printer Filament Spool Sizes", [
        Paragraph("What fits", h2),
        table(FIT_HEAD, [list(r.values()) for r in data["fit_limits"]], [130, 80, 80, 270, 160]),
        Spacer(1, 8),
        table(QUICK_HEAD, [list(r.values()) for r in data["quick_reference"]], [170, 90, 90, 370]),
        Paragraph("Spools, A to Z", h2),
        table(SPOOL_HEAD + ["Notes"], [[s[k] for k in SPOOL_KEYS + ["notes"]] for s in data["spools"]],
              [88, 92, 46, 42, 40, 42, 42, 54, 38, 236]),
        Spacer(1, 8),
        para("~ means an estimate. A dash means not published or not measured. Measure your spool before relying on a tight fit."),
        para("Source codes: " + "; ".join(f"{k} = {v}" for k, v in SOURCES) + "."),
    ])


def build(root=ROOT):
    data = check(root)
    today = date.today()
    updated = f"{today:%B} {today.day}, {today.year}"
    (root / "README.md").write_text(readme(data, updated), encoding="utf-8", newline="\n")
    (root / "index.html").write_text(web_page(data, updated), encoding="utf-8", newline="\n")
    pdfs(data, updated, root)


if __name__ == "__main__":
    try:
        check() if "--check" in sys.argv else build()
    except ValueError as e:
        sys.exit(f"Problem in the lists:\n{e}")
    print("OK")