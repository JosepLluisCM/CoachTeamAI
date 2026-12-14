#!/usr/bin/env python3
"""Markdown → HTML mínimo para la web (solo biblioteca estándar: el build de Pages no instala nada).

Cubre lo que usan los ficheros de la revisión: títulos, párrafos, tablas (con alineación),
listas con y sin número (anidadas), citas, bloques de código, separadores y, en línea,
`código`, **negrita**, *cursiva*, ~~tachado~~ y enlaces (solo http/https son enlaces; el resto
se queda en texto, porque en la web no hay ficheros del repo a los que ir).

Todo el texto se escapa: lo que sale es seguro para innerHTML.

Uso:
  from mdlite import to_html
  python3 scripts/mdlite.py --selftest
"""

import html
import re
import sys

_LIST = re.compile(r"^(\s*)([-*+]|(\d+)[.)])\s+(.*)$")
_HEAD = re.compile(r"^(#{1,6})\s+(.*?)\s*#*\s*$")
_HR = re.compile(r"^\s*([-*_])(\s*\1){2,}\s*$")
_SEP = re.compile(r"^\s*\|?\s*:?-{2,}:?\s*(\|\s*:?-{2,}:?\s*)*\|?\s*$")
_FENCE = re.compile(r"^\s*(```|~~~)")


def _esc(s: str) -> str:
    return html.escape(s, quote=True)


def inline(text: str) -> str:
    """Una línea de Markdown → HTML escapado."""
    codes = []

    def code(m):
        codes.append(f"<code>{_esc(m.group(2).strip())}</code>")
        return f"\x01{len(codes) - 1}\x01"

    s = _span(re.sub(r"(`+)(.+?)\1", code, text))  # el código, aparte: dentro no hay formato
    return re.sub(r"\x01(\d+)\x01", lambda m: codes[int(m.group(1))], s)


def _span(s: str) -> str:
    s = _esc(s.replace("\\|", "|"))
    links = []

    def link(m):
        label, url = m.group(1), html.unescape(m.group(2)).strip()
        if re.match(r"https?://", url):
            links.append(f'<a href="{_esc(url)}" target="_blank" rel="noopener noreferrer">{label}</a>')
        else:
            links.append(label)
        return f"\x00{len(links) - 1}\x00"

    s = re.sub(r"\[([^\]]+)\]\(([^)\s]+)(?:\s+&quot;[^)]*&quot;)?\)", link, s)
    s = re.sub(r"\*\*(?=\S)(.+?)(?<=\S)\*\*", r"<strong>\1</strong>", s)
    s = re.sub(r"(?<![\w*])\*(?=[^\s*])(.+?)(?<=[^\s*])\*(?![\w*])", r"<em>\1</em>", s)
    s = re.sub(r"~~(?=\S)(.+?)(?<=\S)~~", r"<del>\1</del>", s)
    s = re.sub(r"\x00(\d+)\x00", lambda m: links[int(m.group(1))], s)
    return s


def _cells(row: str) -> list[str]:
    """Parte una fila de tabla por los | que no están escapados ni dentro de `código`."""
    row = row.strip()
    if row.startswith("|"):
        row = row[1:]
    if row.endswith("|") and not row.endswith("\\|"):
        row = row[:-1]
    cells, cur, ticks, i = [], [], False, 0
    while i < len(row):
        c = row[i]
        if c == "\\" and i + 1 < len(row) and row[i + 1] == "|":
            cur.append("\\|")
            i += 2
            continue
        if c == "`":
            ticks = not ticks
        if c == "|" and not ticks:
            cells.append("".join(cur).strip())
            cur = []
        else:
            cur.append(c)
        i += 1
    cells.append("".join(cur).strip())
    return cells


def _table(lines: list[str]) -> str:
    head, aligns = _cells(lines[0]), []
    for c in _cells(lines[1]):
        c = c.strip()
        aligns.append("r" if c.endswith(":") and not c.startswith(":") else "c" if c.startswith(":") and c.endswith(":") else "")
    def row(cells, tag):
        tds = []
        for i in range(len(head)):
            cell = cells[i] if i < len(cells) else ""
            a = aligns[i] if i < len(aligns) else ""
            cls = f' class="{a}"' if a else ""
            tds.append(f"<{tag}{cls}>{inline(cell)}</{tag}>")
        return "<tr>" + "".join(tds) + "</tr>"
    body = "".join(row(_cells(l), "td") for l in lines[2:])
    return f'<div class="tbl-wrap"><table class="tbl md"><thead>{row(head, "th")}</thead><tbody>{body}</tbody></table></div>'


def _list(items: list[tuple[int, bool, int, str]]) -> str:
    """items: (sangría, ordenada, número inicial, texto). Anida por sangría."""
    out, stack = [], []  # stack: (sangría, etiqueta)
    for ind, ordered, start, text in items:
        tag = "ol" if ordered else "ul"
        while stack and ind < stack[-1][0]:
            out.append(f"</li></{stack.pop()[1]}>")
        if stack and ind == stack[-1][0] and tag != stack[-1][1]:
            out.append(f"</li></{stack.pop()[1]}>")
        if stack and ind == stack[-1][0]:
            out.append("</li>")
        else:
            attr = f' start="{start}"' if ordered and start != 1 else ""
            out.append(f"<{tag}{attr}>")
            stack.append((ind, tag))
        out.append("<li>" + inline(text))
    while stack:
        out.append(f"</li></{stack.pop()[1]}>")
    return "".join(out)


def to_html(md: str) -> str:
    lines = md.replace("\r\n", "\n").split("\n")
    out, para, i, n = [], [], 0, len(lines)

    def flush():
        if para:
            out.append("<p>" + "<br>".join(inline(p.strip()) for p in para) + "</p>")
            para.clear()

    def para_add(line):
        # salto duro solo con dos espacios o \ al final; si no, se une con espacio
        hard = bool(para) and (para[-1].endswith("  ") or para[-1].endswith("\\"))
        if para and not hard:
            para[-1] = para[-1].rstrip() + " " + line.lstrip()
        else:
            if para:
                para[-1] = para[-1].rstrip(" \\")
            para.append(line.lstrip())

    while i < n:
        line = lines[i]
        if not line.strip():
            flush(); i += 1; continue
        if _FENCE.match(line):
            flush()
            fence, body = _FENCE.match(line).group(1), []
            i += 1
            while i < n and not lines[i].strip().startswith(fence):
                body.append(lines[i]); i += 1
            out.append("<pre><code>" + _esc("\n".join(body)) + "</code></pre>")
            i += 1
            continue
        m = _HEAD.match(line)
        if m:
            flush()
            lvl = len(m.group(1))
            out.append(f"<h{lvl}>{inline(m.group(2))}</h{lvl}>")
            i += 1
            continue
        if _HR.match(line):
            flush(); out.append("<hr>"); i += 1; continue
        if line.lstrip().startswith("|") and i + 1 < n and _SEP.match(lines[i + 1]):
            flush()
            block = [line, lines[i + 1]]
            i += 2
            while i < n and lines[i].lstrip().startswith("|"):
                block.append(lines[i]); i += 1
            out.append(_table(block))
            continue
        if line.lstrip().startswith(">"):
            flush()
            block = []
            while i < n and lines[i].lstrip().startswith(">"):
                block.append(re.sub(r"^\s*>\s?", "", lines[i])); i += 1
            out.append("<blockquote>" + to_html("\n".join(block)) + "</blockquote>")
            continue
        m = _LIST.match(line)
        if m:
            flush()
            items = []
            while i < n:
                l = lines[i]
                lm = _LIST.match(l)
                if lm:
                    items.append([len(lm.group(1).expandtabs(4)), lm.group(3) is not None,
                                  int(lm.group(3) or 1), lm.group(4)])
                    i += 1
                elif l.strip() and l[:1] in " \t" and items:  # continuación del punto anterior
                    items[-1][3] += " " + l.strip(); i += 1
                elif not l.strip():
                    j = i
                    while j < n and not lines[j].strip():
                        j += 1
                    if j < n and (_LIST.match(lines[j]) or lines[j][:1] in " \t"):
                        i = j  # lista con huecos: sigue
                    else:
                        break
                else:
                    break
            out.append(_list([tuple(x) for x in items]))
            continue
        para_add(line)
        i += 1
    flush()
    return "\n".join(out)


def _selftest() -> None:
    h = to_html("# Plan <x>\n\n> Rol: Jefe · `a|b`\n\n| A | B |\n|---|---:|\n| **x** \\| y | `c|d` |\n| 1 |\n\n"
                "- uno\n  - dos *it* ~~no~~\n- tres\n\n1. a\n2. b\n\n3. c\n\n[v](https://y.com/?a=1&b=2) [doc](../x.md)\n\n---\n\n```\n<b>\n```")
    assert "<h1>Plan &lt;x&gt;</h1>" in h, h
    assert "<blockquote><p>Rol: Jefe · <code>a|b</code></p></blockquote>" in h, h
    assert '<th class="r">B</th>' in h and "<td><strong>x</strong> | y</td>" in h and "<td class=\"r\"><code>c|d</code></td>" in h, h
    assert "<tr><td>1</td><td class=\"r\"></td></tr>" in h, h  # fila corta: celdas vacías
    assert "<ul><li>uno<ul><li>dos <em>it</em> <del>no</del></li></ul></li><li>tres</li></ul>" in h, h
    assert "<ol><li>a</li><li>b</li><li>c</li></ol>" in h, h
    assert '<a href="https://y.com/?a=1&amp;b=2" target="_blank" rel="noopener noreferrer">v</a> doc' in h, h
    assert "<hr>" in h and "<pre><code>&lt;b&gt;</code></pre>" in h, h
    assert "<script" not in to_html("<script>alert(1)</script>")
    assert to_html("a\nb") == "<p>a b</p>" and to_html("a  \nb") == "<p>a<br>b</p>"
    assert to_html("**`x`** y") == "<p><strong><code>x</code></strong> y</p>", to_html("**`x`** y")
    assert to_html("snake_case y 2*3*4") == "<p>snake_case y 2*3*4</p>", to_html("snake_case y 2*3*4")
    print("mdlite selftest OK")


if __name__ == "__main__":
    if "--selftest" in sys.argv:
        _selftest()
    else:
        sys.stdout.write(to_html(sys.stdin.read()))
