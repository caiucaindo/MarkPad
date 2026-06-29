from marcanotas.view_modes import ViewMode, next_mode


def test_next_mode_cycles_three_main_screens() -> None:
    assert next_mode(ViewMode.SPLIT) == ViewMode.EDITOR
    assert next_mode(ViewMode.EDITOR) == ViewMode.FOCUS
    assert next_mode(ViewMode.FOCUS) == ViewMode.SPLIT
