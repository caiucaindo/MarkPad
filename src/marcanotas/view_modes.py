from __future__ import annotations

from enum import Enum


class ViewMode(str, Enum):
    SPLIT = "split"
    EDITOR = "editor"
    FOCUS = "focus"


def next_mode(mode: ViewMode) -> ViewMode:
    order = (ViewMode.SPLIT, ViewMode.EDITOR, ViewMode.FOCUS)
    return order[(order.index(mode) + 1) % len(order)]
