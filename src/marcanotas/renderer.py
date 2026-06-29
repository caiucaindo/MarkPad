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


PYGMENTS_CSS = HtmlFormatter(style="native").get_style_defs(".highlight") if HtmlFormatter else ""

PAGE_CSS = f"""
body {{ margin: 0; padding: 18px; background: #1b1b1b; color: #dcdcdc;
       font-family: 'Roboto', 'Segoe UI Variable', 'Segoe UI', system-ui, sans-serif; font-size: 15px; line-height: 1.68; }}
h1, h2, h3, h4, h5, h6 {{ color: #f0f0f0; line-height: 1.18; margin: 0.8em 0 0.36em; letter-spacing: -0.02em; }}
h1 {{ font-size: 1.9em; }}
h2 {{ font-size: 1.45em; }}
h3 {{ font-size: 1.18em; }}
p {{ margin: 0.42em 0 0.86em; }}
strong {{ color: #ffffff; }}
code {{ background: #2b2b2b; color: #eeeeee; border: 1px solid #3a3a3a;
       border-radius: 5px; padding: 1px 5px; font-family: 'Cascadia Mono', Consolas, monospace; }}
pre, .highlight {{ background: #202020; color: #eeeeee; border: 1px solid #343434;
       border-radius: 9px; padding: 12px; overflow: auto; }}
pre code, .highlight code {{ background: transparent; border: 0; padding: 0; }}
blockquote {{ border-left: 3px solid #777777; margin: 0.95em 0; padding: 8px 12px;
              background: #222222; color: #cfcfcf; border-radius: 0 7px 7px 0; }}
a {{ color: #cfcfcf; text-decoration: underline; text-underline-offset: 3px; }}
ul, ol {{ padding-left: 1.45em; }}
li {{ margin: .14em 0; }}
hr {{ border: 0; border-top: 1px solid #343434; margin: 1.3em 0; }}
table {{ border-collapse: collapse; width: 100%; margin: 1em 0; border-radius: 8px; overflow: hidden; }}
td, th {{ border: 1px solid #343434; padding: 7px 9px; }}
th {{ background: #252525; color: #f0f0f0; }}
tr:nth-child(even) {{ background: #202020; }}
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
    info = (token.info or "").strip().split(maxsplit=1)
    language = info[0] if info else ""
    if highlight is None or get_lexer_by_name is None or TextLexer is None or HtmlFormatter is None:
        return f"<pre><code>{escape(code)}</code></pre>"
    try:
        lexer = get_lexer_by_name(language) if language else TextLexer()
    except Exception:
        lexer = TextLexer()
    return highlight(code, lexer, HtmlFormatter(nowrap=False, cssclass="highlight"))
