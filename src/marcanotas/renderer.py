from __future__ import annotations

from html import escape

try:
    from markdown_it import MarkdownIt
except ModuleNotFoundError:  # permite testes/checagem antes de instalar dependências
    MarkdownIt = None  # type: ignore[assignment]


PAGE_CSS = """
body { margin: 0; padding: 18px; background: #fff7bf; color: #1f1f1f;
       font-family: 'Segoe UI', system-ui, sans-serif; font-size: 15px; line-height: 1.58; }
h1, h2, h3 { line-height: 1.2; margin-top: 0.9em; }
code { background: rgba(0,0,0,.08); border-radius: 4px; padding: 1px 4px; }
pre { background: rgba(255,255,255,.65); border: 1px solid rgba(0,0,0,.12);
      border-radius: 8px; padding: 10px; overflow: auto; }
blockquote { border-left: 4px solid rgba(0,0,0,.25); margin-left: 0; padding-left: 12px; color: #4a4630; }
a { color: #705a00; }
table { border-collapse: collapse; width: 100%; }
td, th { border: 1px solid rgba(0,0,0,.18); padding: 6px; }
"""


def render_markdown(markdown: str) -> str:
    if MarkdownIt is None:
        body = "<pre>" + escape(markdown) + "</pre>"
    else:
        md = MarkdownIt("commonmark", {"html": False, "linkify": True}).enable("table")
        body = md.render(markdown)
    return f"<!doctype html><html><head><style>{PAGE_CSS}</style></head><body>{body}</body></html>"
