"""Convierte un .md de athlete/ o system/ en un .html legible, al lado del original.

Uso (desde la raíz):
    uv run --project mcp python scripts/md_to_html.py athlete/goals/drafts/2026-09-19_PROPOSAL.md

Las propuestas para el atleta se leen en HTML (decisión del 19-sep); el .md es la fuente.
"""
import sys
from pathlib import Path

# ponytail: markdown-it llega como dependencia de rich (vía el MCP); si desaparece, añadirlo a mcp/pyproject.toml
from markdown_it import MarkdownIt

CSS = """
:root { --bg:#fff; --fg:#1d232a; --muted:#5b6672; --line:#dde3ea; --head:#f3f6f9; --accent:#0a6ebd; }
@media (prefers-color-scheme: dark) {
  :root { --bg:#14181d; --fg:#e4e9ee; --muted:#9aa6b2; --line:#2c343d; --head:#1c232b; --accent:#5aaef0; }
}
body { background:var(--bg); color:var(--fg); font:16px/1.55 system-ui, -apple-system, "Segoe UI", sans-serif;
       max-width:880px; margin:0 auto; padding:24px 16px 64px; }
h1 { font-size:1.7em; margin-top:0; } h2 { margin-top:2em; padding-bottom:.2em; border-bottom:1px solid var(--line); }
h3 { margin-top:1.5em; } a { color:var(--accent); }
blockquote { margin:1em 0; padding:.2em 1em; border-left:3px solid var(--accent); color:var(--muted); }
table { border-collapse:collapse; width:100%; margin:1em 0; font-size:.95em; display:block; overflow-x:auto; }
th, td { border:1px solid var(--line); padding:6px 10px; text-align:left; vertical-align:top; }
th { background:var(--head); } code { background:var(--head); padding:1px 4px; border-radius:4px; }
hr { border:0; border-top:1px solid var(--line); margin:2em 0; }
"""


def convert(md_path: Path) -> Path:
    text = md_path.read_text(encoding="utf-8")
    title = next((l.lstrip("# ").strip() for l in text.splitlines() if l.startswith("# ")), md_path.stem)
    body = MarkdownIt("commonmark").enable("table").enable("strikethrough").render(text)
    html = (f'<!doctype html>\n<html lang="es">\n<head>\n<meta charset="utf-8">\n'
            f'<meta name="viewport" content="width=device-width, initial-scale=1">\n'
            f"<title>{title}</title>\n<style>{CSS}</style>\n</head>\n<body>\n{body}</body>\n</html>\n")
    out = md_path.with_suffix(".html")
    out.write_text(html, encoding="utf-8", newline="\n")
    return out


if __name__ == "__main__":
    for arg in sys.argv[1:]:
        print(convert(Path(arg)))
