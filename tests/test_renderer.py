from marcanotas.renderer import render_markdown


def test_render_markdown_wraps_html_document() -> None:
    html = render_markdown("# Título")

    assert html.startswith("<!doctype html>")
    assert "Título" in html
    assert "<style>" in html


def test_render_markdown_supports_quotes_and_code_blocks() -> None:
    html = render_markdown("> citação\n\n```python\nprint('ok')\n```")

    assert "blockquote" in html
    assert "citação" in html
    assert "highlight" in html or "<pre><code>" in html
