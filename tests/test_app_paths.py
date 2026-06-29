from pathlib import Path

from marcanotas.app import needs_markdown_save_confirmation, save_path_for_markdown


def test_txt_files_are_saved_as_markdown() -> None:
    assert save_path_for_markdown(Path("nota.txt")) == Path("nota.md")
    assert save_path_for_markdown(Path("nota")) == Path("nota.md")


def test_markdown_files_keep_original_extension() -> None:
    assert save_path_for_markdown(Path("nota.md")) == Path("nota.md")
    assert save_path_for_markdown(Path("nota.markdown")) == Path("nota.markdown")


def test_quick_save_confirmation_only_for_non_markdown() -> None:
    assert needs_markdown_save_confirmation(Path("nota.txt"))
    assert needs_markdown_save_confirmation(Path("nota"))
    assert not needs_markdown_save_confirmation(Path("nota.md"))
    assert not needs_markdown_save_confirmation(None)
