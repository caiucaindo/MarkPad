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
body {{ margin: 0; padding: 24px; background: #0a0f1f; color: #dce7f8;
       font-family: 'Segoe UI Variable', 'Segoe UI', system-ui, sans-serif; font-size: 15px; line-height: 1.72; }}
h1, h2, h3, h4, h5, h6 {{ color: #f8fbff; line-height: 1.16; margin: 0.9em 0 0.38em; letter-spacing: -0.035em; }}
h1 {{ font-size: 2.08em; }}
h2 {{ font-size: 1.62em; }}
h3 {{ font-size: 1.28em; }}
p {{ margin: 0.45em 0 0.95em; }}
strong {{ color: #ffffff; }}
code {{ background: rgba(20,184,166,.14); color: #7dd3fc; border: 1px solid rgba(125,211,252,.14);
       border-radius: 7px; padding: 2px 6px; font-family: 'Cascadia Mono', Consolas, monospace; }}
pre, .highlight {{ background: #080d19; color: #e5e7eb; border: 1px solid rgba(148,163,184,.18);
      border-radius: 16px; padding: 15px; overflow: auto; box-shadow: 0 16px 38px rgba(0,0,0,.24); }}
pre code, .highlight code {{ background: transparent; border: 0; padding: 0; }}
blockquote {{ border-left: 4px solid #2dd4bf; margin: 1.05em 0; padding: 11px 15px;
              background: rgba(20,184,166,.10); color: #c7f9f1; border-radius: 0 14px 14px 0; }}
a {{ color: #7dd3fc; text-decoration: none; font-weight: 700; }}
a:hover {{ color: #a5f3fc; text-decoration: underline; }}
ul, ol {{ padding-left: 1.45em; }}
li {{ margin: .16em 0; }}
hr {{ border: 0; border-top: 1px solid rgba(148,163,184,.20); margin: 1.4em 0; }}
table {{ border-collapse: collapse; width: 100%; margin: 1em 0; border-radius: 14px; overflow: hidden; }}
td, th {{ border: 1px solid rgba(148,163,184,.20); padding: 9px 11px; }}
th {{ background: rgba(30,41,59,.76); color: #f8fbff; }}
tr:nth-child(even) {{ background: rgba(148,163,184,.06); }}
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
