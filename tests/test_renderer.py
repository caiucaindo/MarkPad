from marcanotas.renderer import render_markdown


def test_render_markdown_wraps_html_document() -> None:
    html = render_markdown("# Título")

    assert html.startswith("<!doctype html>")
    assert "Título" in html
    assert "<style>" in html
