from __future__ import annotations

from html import escape

try:
    from markdown_it import MarkdownIt
except ModuleNotFoundError:  # permite testes/checagem antes de instalar dependências
    MarkdownIt = None  # type: ignore[assignment]

try:
    from pygments import highlight
    from pygments.formatters import HtmlFormatter
    from pygments.lexers import TextLexer, get_lexer_by_name
except ModuleNotFoundError:  # permite testes/checagem antes de instalar dependências
    highlight = None  # type: ignore[assignment]
    HtmlFormatter = None  # type: ignore[assignment]
    TextLexer = None  # type: ignore[assignment]
    get_lexer_by_name = None  # type: ignore[assignment]


PYGMENTS_CSS = HtmlFormatter(style="friendly").get_style_defs(".highlight") if HtmlFormatter else ""

PAGE_CSS = f"""
body {{ margin: 0; padding: 14px; background: #fff7bf; color: #1f1f1f;
       font-family: 'Segoe UI', system-ui, sans-serif; font-size: 15px; line-height: 1.62; }}
h1, h2, h3, h4, h5, h6 {{ line-height: 1.18; margin: 0.75em 0 0.35em; }}
p {{ margin: 0.45em 0 0.8em; }}
code {{ background: rgba(0,0,0,.08); border-radius: 5px; padding: 2px 5px;
       font-family: 'Cascadia Mono', Consolas, monospace; }}
pre, .highlight {{ background: rgba(255,255,255,.72); border: 1px solid rgba(0,0,0,.14);
      border-radius: 10px; padding: 11px; overflow: auto; }}
pre code, .highlight code {{ background: transparent; padding: 0; }}
blockquote {{ border-left: 5px solid #d9a400; margin: 0.8em 0; padding: 7px 12px;
              background: rgba(255,255,255,.42); color: #4a4630; border-radius: 0 8px 8px 0; }}
a {{ color: #705a00; }}
ul, ol {{ padding-left: 1.45em; }}
table {{ border-collapse: collapse; width: 100%; margin: 0.8em 0; }}
td, th {{ border: 1px solid rgba(0,0,0,.18); padding: 6px 8px; }}
th {{ background: rgba(255,255,255,.5); }}
{PYGMENTS_CSS}
"""


def render_markdown(markdown: str) -> str:
    if MarkdownIt is None:
        body = "<pre>" + escape(markdown) + "</pre>"
    else:
        md = MarkdownIt("commonmark", {"html": False, "linkify": True}).enable("table")
        md.add_render_rule("fence", render_fence)
        body = md.render(markdown)
    return f"<!doctype html><html><head><style>{PAGE_CSS}</style></head><body>{body}</body></html>"


def render_fence(self, tokens, idx, options, env) -> str:  # type: ignore[no-untyped-def]
    token = tokens[idx]
    code = token.content
    language = (token.info or "").strip().split(maxsplit=1)[0]
    if highlight is None or get_lexer_by_name is None or TextLexer is None or HtmlFormatter is None:
        return f"<pre><code>{escape(code)}</code></pre>"
    try:
        lexer = get_lexer_by_name(language) if language else TextLexer()
    except Exception:
        lexer = TextLexer()
    return highlight(code, lexer, HtmlFormatter(nowrap=False, cssclass="highlight"))
