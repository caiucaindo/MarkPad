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


PYGMENTS_CSS = HtmlFormatter(style="github-dark").get_style_defs(".highlight") if HtmlFormatter else ""

PAGE_CSS = f"""
body {{ margin: 0; padding: 22px; background: #f8fafc; color: #172033;
       font-family: 'Segoe UI', system-ui, sans-serif; font-size: 15px; line-height: 1.68; }}
h1, h2, h3, h4, h5, h6 {{ color: #0f172a; line-height: 1.16; margin: 0.85em 0 0.35em; letter-spacing: -0.025em; }}
h1 {{ font-size: 2em; }}
h2 {{ font-size: 1.55em; }}
p {{ margin: 0.45em 0 0.9em; }}
code {{ background: #e0f2fe; color: #075985; border-radius: 7px; padding: 2px 6px;
       font-family: 'Cascadia Mono', Consolas, monospace; }}
pre, .highlight {{ background: #0f172a; color: #e5e7eb; border: 1px solid rgba(15,23,42,.1);
      border-radius: 14px; padding: 14px; overflow: auto; box-shadow: 0 14px 34px rgba(15,23,42,.12); }}
pre code, .highlight code {{ background: transparent; padding: 0; }}
blockquote {{ border-left: 5px solid #14b8a6; margin: 1em 0; padding: 10px 14px;
              background: #ecfeff; color: #155e75; border-radius: 0 12px 12px 0; }}
a {{ color: #2563eb; text-decoration: none; font-weight: 600; }}
ul, ol {{ padding-left: 1.45em; }}
table {{ border-collapse: collapse; width: 100%; margin: 1em 0; border-radius: 12px; overflow: hidden; }}
td, th {{ border: 1px solid #dbe4ef; padding: 8px 10px; }}
th {{ background: #eef6ff; color: #0f172a; }}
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
