"""Render the public activity and language breakdown in the profile's visual style."""
from datetime import date
import xml.etree.ElementTree as ET

SVG = "http://www.w3.org/2000/svg"
PAPER = "#f8f9f8"
MUTED = "#c6d1d6"
GOLD = "#e5bd82"
COLORS = (GOLD, "#93b8c7", "#94b5a7", "#c69c92", "#a7a5ba")


def compact_number(value):
    if value < 1000:
        return str(value)
    divisor, suffix = (1_000_000, "M") if value >= 1_000_000 else (1000, "k")
    return f"{value / divisor:.1f}".replace(".", ",") + suffix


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


def render_activity(summary, activity, atlas, mobile):
    rows = language_rows(activity["languages"])
    updated = date.fromisoformat(summary["as_of"]).strftime("%d/%m/%Y")
    recent = [(r["name"], date.fromisoformat(r["date"]).strftime("%d/%m")) for r in summary["recent"]]
    total = activity["commits"] + activity["prs"] + activity["issues"]
    projects = "1 projeto" if activity["active_projects"] == 1 else f"{activity['active_projects']} projetos"
    scope = "Projetos públicos próprios, exceto forks e este perfil."
    rule = "Um dia ativo inclui commit na branch principal, pull request ou issue de minha autoria."
    desc = [
        f"{summary['projects']} projetos públicos e {summary['stars']} estrelas. Atualizado em {updated}.",
        "Repositórios atualizados: " + ", ".join(f"{name} ({day})" for name, day in recent) + "." if recent
        else "Nenhum envio recente.",
        f"Nos últimos 365 dias, {activity['commits']} commits, {activity['prs']} pull requests e {activity['issues']} issues em {projects}.",
        f"Sequência atual de {days(activity['current'])} e maior sequência de {days(activity['longest'])}.",
        "Linguagens por volume de código: " + ", ".join(f"{name} {percent(part)}" for name, part in rows) + "."
        if rows else "Sem linguagens identificadas.",
        scope, rule, "Fonte: API do GitHub. Datas em America/Fortaleza.",
    ]
    width = 480 if mobile else 1200
    pad = 26 if mobile else 44
    column = width - 2 * pad if mobile else 514
    right = pad if mobile else 646
    heading = 24 if mobile else 26
    body = 21 if mobile else 23
    root = ET.Element(f"{{{SVG}}}svg", {"width": str(width), "role": "img", "aria-labelledby": "title desc"})
    ET.SubElement(root, f"{{{SVG}}}title", id="title").text = "Atividade pública de Bruno Ferreira"
    ET.SubElement(root, f"{{{SVG}}}desc", id="desc").text = " ".join(desc)
    defs = ET.SubElement(root, f"{{{SVG}}}defs")
    glyph_ids = set()

    def rect(x, y, w, h, color, radius=0):
        return ET.SubElement(root, f"{{{SVG}}}rect", {
            "x": f"{x:g}", "y": f"{y:g}", "width": f"{w:g}", "height": f"{h:g}",
            "rx": str(radius), "fill": color,
        })

    def measure(text, face, size):
        font = atlas[face]
        chars = font["characters"]
        return sum(chars.get(c, chars["?"])["advance"] for c in text) * size / font["units"]

    def label(text, x, y, size=body, color=PAPER, face="sans", align="left", max_width=None):
        group = ET.SubElement(root, f"{{{SVG}}}g", {"aria-label": text, "data-face": face, "fill": color})
        if max_width and measure(text, face, size) > max_width:
            while text and measure(text + "…", face, size) > max_width:
                text = text[:-1]
            text += "…"
        if align == "right":
            x -= measure(text, face, size)
        font = atlas[face]
        scale = size / font["units"]
        group.set("transform", f"translate({x:.2f} {y:g}) scale({scale:g} {-scale:g})")
        cursor = 0
        for char in text:
            char = char if char in font["characters"] else "?"
            glyph = font["characters"][char]
            if glyph["path"]:
                key = f"{face}-{ord(char):x}"
                if key not in glyph_ids:
                    ET.SubElement(defs, f"{{{SVG}}}path", id=key, d=glyph["path"])
                    glyph_ids.add(key)
                ET.SubElement(group, f"{{{SVG}}}use", href="#" + key, x=str(cursor))
            cursor += glyph["advance"]

    bg = rect(1, 1, width - 2, 0, "#12232f", 14)
    bg.set("stroke", "#344956")
    line = "#41545f"
    label("Atividade pública", pad, 49 if mobile else 57, 30 if mobile else 34, face="bold")
    if mobile:
        label("Atualizado em " + updated, pad, 81, 20, MUTED)
    else:
        label("Atualizado em " + updated, width - pad, 55, 21, MUTED, align="right")
    rect(pad, 101 if mobile else 83, width - 2 * pad, 1, line)

    y = 159 if mobile else 163
    for index, (value, caption) in enumerate(((summary["projects"], "Projetos públicos"), (summary["stars"], "Estrelas"))):
        x = pad + index * column / 2
        label(compact_number(value), x, y, 48 if mobile else 54, GOLD if index == 0 else PAPER, "bold")
        label(caption, x, y + 32)
    recent_y = 244 if mobile else 124
    label("Repositórios atualizados", right, recent_y, heading, face="bold")
    if not recent:
        label("Nenhum envio recente", right, recent_y + 38, color=MUTED)
    for index, (name, day) in enumerate(recent):
        y = recent_y + 37 + index * 32
        label(name, right, y, max_width=column - 92)
        label(day, right + column, y, color=GOLD, align="right")

    split = 374 if mobile else 248
    rect(pad, split, width - 2 * pad, 1, line)
    if not mobile:
        rect(601, 104, 1, split - 122, line)
    top = split + 43
    label("Atividade em 365 dias", pad, top, heading, face="bold")
    noun = "contribuição" if total == 1 else "contribuições"
    label(f"{total} {noun} em {projects}", pad, top + 34, color=MUTED)
    for index, (key, caption) in enumerate((("commits", "Commits"), ("prs", "Pull requests"), ("issues", "Issues"))):
        x = pad + index * column / 3
        label(compact_number(activity[key]), x, top + 93, 43 if mobile else 48, GOLD, "bold")
        label(caption, x, top + 125)
    rect(pad, top + 148, column, 1, line)
    for index, (key, caption) in enumerate((("current", "Sequência atual"), ("longest", "Maior sequência"))):
        x = pad + index * column / 2
        label(days(activity[key]), x, top + 188, 29 if mobile else 33, face="bold")
        label(caption, x, top + 219, color=MUTED)

    lang_top = top + 279 if mobile else top
    if mobile:
        rect(pad, lang_top - 42, column, 1, line)
    label("Linguagens", right, lang_top, heading, face="bold")
    label("Participação no volume de código", right, lang_top + 34, color=MUTED)
    cursor = right
    if not rows:
        label("Sem linguagens identificadas", right, lang_top + 86)
    for index, (name, part) in enumerate(rows):
        color = COLORS[index]
        rect(cursor, lang_top + 55, column * part, 12, color)
        cursor += column * part
        y = lang_top + 101 + index * 32
        rect(right, y - 14, 11, 11, color, 3)
        label(name, right + 23, y, max_width=column - 126)
        label(percent(part), right + column, y, color=PAPER, face="bold", align="right")

    bottom = max(top + 219, lang_top + 101 + (max(1, len(rows)) - 1) * 32) + 25
    if not mobile:
        rect(601, top - 21, 1, bottom - top + 2, line)
    rect(pad, bottom, width - 2 * pad, 1, line)
    footer_size = 19 if mobile else 20
    y = bottom + 33
    for sentence in (scope, rule):
        current = ""
        for word in sentence.split():
            candidate = (current + " " + word).strip()
            if current and measure(candidate, "sans", footer_size) > width - 2 * pad:
                label(current, pad, y, footer_size, MUTED)
                y += 27
                current = word
            else:
                current = candidate
        label(current, pad, y, footer_size, MUTED)
        y += 27
    height = y + 1
    root.set("height", str(height))
    root.set("viewBox", f"0 0 {width} {height}")
    bg.set("height", str(height - 2))
    return ET.tostring(root, encoding="unicode")
