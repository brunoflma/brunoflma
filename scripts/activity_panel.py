"""Render the public activity and language breakdown in the profile's visual style."""
import xml.etree.ElementTree as ET

SVG = "http://www.w3.org/2000/svg"
PAPER = "#f8f9f8"
MUTED = "#c6d1d6"
GOLD = "#e5bd82"
COLORS = (GOLD, "#93b8c7", "#94b5a7", "#c69c92", "#a7a5ba")


def draw_glyphs(target, value, font, size, x, y, color, align="left"):
    glyphs = [font["characters"].get(char, font["characters"].get("?")) for char in value]
    scale = size / font["units"]
    width = sum(glyph["advance"] for glyph in glyphs) * scale
    if align == "center":
        x -= width / 2
    elif align == "right":
        x -= width
    group = ET.SubElement(target, f"{{{SVG}}}g", {
        "fill": color, "transform": f"translate({round(x, 2):g} {y:g}) scale({scale:.6f} {-scale:.6f})",
    })
    cursor = 0
    for glyph in glyphs:
        if glyph["path"]:
            ET.SubElement(group, f"{{{SVG}}}path", {"transform": f"translate({cursor:.2f} 0)", "d": glyph["path"]})
        cursor += glyph["advance"]


def language_rows(languages):
    rows = sorted(((name, count) for name, count in languages.items() if count > 0), key=lambda r: (-r[1], r[0]))
    total = sum(count for _, count in rows)
    if len(rows) > len(COLORS):
        rows = rows[:4] + [("Outras", sum(count for _, count in rows[4:]))]
    return [(name, count / total) for name, count in rows]


def percent(fraction):
    return "<0,1%" if fraction < .0005 else f"{fraction * 100:.1f}%".replace(".", ",")


def days(count):
    return f"{count} dia" if count == 1 else f"{count} dias"


def render_activity(data, atlas, mobile):
    rows = language_rows(data["languages"])
    width = 600 if mobile else 1200
    height = 496 + max(1, len(rows)) * 36 if mobile else 336
    root = ET.Element(f"{{{SVG}}}svg", {
        "width": str(width), "height": str(height), "viewBox": f"0 0 {width} {height}",
        "role": "img", "aria-labelledby": "title desc",
    })
    ET.SubElement(root, f"{{{SVG}}}title", id="title").text = "Atividade nos projetos públicos de Bruno Ferreira"
    legend = ", ".join(f"{name} {percent(fraction)}" for name, fraction in rows)
    projects = "1 projeto" if data["active_projects"] == 1 else f"{data['active_projects']} projetos"
    ET.SubElement(root, f"{{{SVG}}}desc", id="desc").text = (
        f"Nos últimos 365 dias, {data['commits']} commits, {data['prs']} pull requests e {data['issues']} issues em {projects}. "
        f"Sequência atual de {days(data['current'])} e maior sequência de {days(data['longest'])}. "
        + (f"Linguagens por volume de código em bytes: {legend}." if rows else "Sem linguagens identificadas.")
    )

    def rect(x, y, w, h, color, radius=0):
        return ET.SubElement(root, f"{{{SVG}}}rect", {
            "x": f"{x:g}", "y": f"{y:g}", "width": f"{w:g}", "height": f"{h:g}", "rx": str(radius), "fill": color,
        })

    def label(text, x, y, size, color=PAPER, face="sans", align="left"):
        group = ET.SubElement(root, f"{{{SVG}}}g", {"aria-label": text})
        draw_glyphs(group, text, atlas[face], size, x, y, color, align)

    bg = rect(1, 1, width - 2, height - 2, "#12232f", 14)
    bg.set("stroke", "#344956")
    left = 34 if mobile else 44
    label("Atividade em 365 dias", left, 58, 38, face="serif")
    total = data["commits"] + data["prs"] + data["issues"]
    subtitle = "1 contribuição" if total == 1 else f"{total} contribuições"
    label(subtitle + " em " + projects, left, 96, 24 if mobile else 22, MUTED)
    for index, (key, caption) in enumerate((("commits", "Commits"), ("prs", "Pull requests"), ("issues", "Issues"))):
        x = left + index * (181 if mobile else 182)
        label(str(data[key]), x, 171, 53, GOLD, "bold")
        label(caption, x, 207, 25 if mobile else 23)
    rect(left, 232, 532 if mobile else 520, 1, "#4d626c")
    for index, (key, caption) in enumerate((("current", "Sequência atual"), ("longest", "Maior sequência"))):
        x = left + index * 272
        label(days(data[key]), x, 280, 32, PAPER, "bold")
        label(caption, x, 313, 24 if mobile else 22, MUTED)

    top = 346 if mobile else 0
    x, w = (34, 532) if mobile else (646, 510)
    if mobile:
        rect(left, top, w, 1, "#4d626c")
    else:
        rect(602, 28, 1, height - 56, "#4d626c")
    label("Linguagens", x, top + 58, 38, face="serif")
    label("Participação no volume de código", x, top + 96, 24 if mobile else 22, MUTED)
    if not rows:
        label("Sem linguagens identificadas", x, top + 145, 24)
    cursor = x
    for index, (name, fraction) in enumerate(rows):
        color = COLORS[index]
        rect(cursor, top + 119, w * fraction, 12, color)
        cursor += w * fraction
        y = top + 169 + index * 36
        rect(x, y - 15, 12, 12, color, 3)
        label(name, x + 26, y, 24)
        label(percent(fraction), x + w, y, 24, PAPER, "bold", "right")
    return ET.tostring(root, encoding="unicode")
