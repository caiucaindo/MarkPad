from __future__ import annotations

import re
import sys
from pathlib import Path

from PySide6.QtCore import QEasingCurve, QPoint, QPointF, QPropertyAnimation, QRect, QRectF, QSize, QTimer, Qt
from PySide6.QtGui import (
    QAction,
    QColor,
    QFont,
    QFontDatabase,
    QFontMetricsF,
    QIcon,
    QKeySequence,
    QPageSize,
    QPainter,
    QPainterPath,
    QPdfWriter,
    QPen,
    QPixmap,
    QTextBlockFormat,
    QTextCharFormat,
    QTextDocument,
)
from PySide6.QtWidgets import (
    QApplication,
    QFileDialog,
    QFrame,
    QMainWindow,
    QMenu,
    QMessageBox,
    QPushButton,
    QHBoxLayout,
    QSplitter,
    QTextBrowser,
    QTextEdit,
    QToolBar,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from marcanotas.renderer import render_markdown
from marcanotas.view_modes import ViewMode, next_mode


MARKDOWN_SUFFIXES = {".md", ".markdown"}
_APP_FONTS_LOADED = False


def app_asset_path(*parts: str) -> Path:
    bundle_root = getattr(sys, "_MEIPASS", None)
    if bundle_root:
        return Path(bundle_root) / "assets" / Path(*parts)
    return Path(__file__).resolve().parents[2] / "assets" / Path(*parts)


def app_icon_path() -> Path:
    return app_asset_path("icon.ico")


def load_app_fonts() -> None:
    global _APP_FONTS_LOADED
    if _APP_FONTS_LOADED:
        return
    fonts_dir = app_asset_path("fonts")
    for font_path in sorted(fonts_dir.glob("*.ttf")):
        QFontDatabase.addApplicationFont(str(font_path))
    _APP_FONTS_LOADED = True


def set_windows_app_id() -> None:
    if not sys.platform.startswith("win"):
        return
    try:
        import ctypes

        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("MarcaNotas.Desktop")
    except Exception:
        return


def line_icon(kind: str, color: str = "#d0d0d0") -> QIcon:
    """Ícones vetoriais leves para manter o acabamento visual sem assets externos."""
    pixmap = QPixmap(32, 32)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    pen = QPen(QColor(color), 2.2, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin)
    painter.setPen(pen)
    painter.setBrush(Qt.BrushStyle.NoBrush)

    if kind == "open":
        painter.drawPath(_folder_path())
        painter.drawLine(QPointF(10, 17), QPointF(22, 17))
    elif kind == "save":
        painter.drawRoundedRect(QRectF(8, 6, 16, 20), 4, 4)
        painter.drawLine(QPointF(11, 6), QPointF(21, 6))
        painter.drawLine(QPointF(12, 20), QPointF(20, 20))
        painter.drawLine(QPointF(12, 24), QPointF(20, 24))
    elif kind == "save_as":
        painter.drawRoundedRect(QRectF(7, 6, 15, 20), 4, 4)
        painter.drawLine(QPointF(10, 20), QPointF(18, 20))
        painter.drawLine(QPointF(19, 13), QPointF(26, 13))
        painter.drawLine(QPointF(23, 9), QPointF(26, 13))
        painter.drawLine(QPointF(23, 17), QPointF(26, 13))
    elif kind == "split":
        painter.drawRoundedRect(QRectF(7, 8, 18, 16), 4, 4)
        painter.drawLine(QPointF(16, 9), QPointF(16, 23))
    elif kind == "editor":
        painter.drawRoundedRect(QRectF(8, 6, 16, 20), 4, 4)
        painter.drawLine(QPointF(11, 13), QPointF(21, 13))
        painter.drawLine(QPointF(11, 17), QPointF(19, 17))
    elif kind == "focus":
        painter.drawEllipse(QRectF(8, 8, 16, 16))
        painter.drawEllipse(QRectF(13, 13, 6, 6))
    elif kind == "list":
        painter.setBrush(QColor(color))
        painter.setPen(Qt.PenStyle.NoPen)
        for y in (9.5, 16, 22.5):
            painter.drawEllipse(QPointF(8, y), 1.8, 1.8)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.setPen(QPen(QColor(color), 1.9, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        for y in (9.5, 16, 22.5):
            painter.drawLine(QPointF(14, y), QPointF(25, y))
    elif kind == "codeblock":
        painter.setPen(QColor(color))
        painter.setFont(QFont("Roboto", 11, QFont.Weight.Bold))
        draw_centered_icon_text(painter, "</>")
    elif kind == "bold":
        painter.setPen(QColor(color))
        painter.setFont(QFont("Roboto", 13, QFont.Weight.Black))
        draw_centered_icon_text(painter, "B")
    elif kind == "italic":
        painter.setPen(QColor(color))
        font = QFont("Roboto", 14, QFont.Weight.Bold)
        font.setItalic(True)
        painter.setFont(font)
        draw_centered_icon_text(painter, "i")
    elif kind == "inline":
        painter.setPen(QColor(color))
        painter.setFont(QFont("Roboto", 16, QFont.Weight.Black))
        draw_centered_icon_text(painter, "‹›")
    elif kind == "quote":
        painter.setPen(QColor(color))
        painter.setFont(QFont("Roboto", 15, QFont.Weight.Bold))
        draw_centered_icon_text(painter, ">")
    painter.end()
    return QIcon(pixmap)


def draw_centered_icon_text(painter: QPainter, text: str, *, y_offset: float = 0) -> None:
    bounds = QFontMetricsF(painter.font()).tightBoundingRect(text)
    point = QPointF(16 - bounds.left() - bounds.width() / 2, 16 + y_offset - bounds.top() - bounds.height() / 2)
    painter.drawText(point, text)


def heading_icon(label: str, color: str = "#ffffff") -> QIcon:
    pixmap = QPixmap(32, 32)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    font = QFont("Roboto", 11)
    font.setWeight(QFont.Weight.Black)
    painter.setFont(font)
    painter.setPen(QColor(color))
    draw_centered_icon_text(painter, label, y_offset=1.5)
    painter.end()
    return QIcon(pixmap)


def window_control_icon(kind: str, color: str = "#d7d7d7") -> QIcon:
    pixmap = QPixmap(32, 32)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.setPen(QPen(QColor(color), 2.2, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
    if kind == "minimize":
        painter.drawLine(QPointF(10, 17), QPointF(22, 17))
    elif kind == "maximize":
        painter.drawRoundedRect(QRectF(10, 10, 12, 12), 1.5, 1.5)
    elif kind == "close":
        painter.drawLine(QPointF(10.5, 10.5), QPointF(21.5, 21.5))
        painter.drawLine(QPointF(21.5, 10.5), QPointF(10.5, 21.5))
    painter.end()
    return QIcon(pixmap)


def _folder_path() -> QPainterPath:
    path = QPainterPath()
    path.moveTo(6, 11)
    path.lineTo(13, 11)
    path.lineTo(16, 14)
    path.lineTo(26, 14)
    path.lineTo(23, 25)
    path.lineTo(6, 25)
    path.closeSubpath()
    return path


def save_path_for_markdown(path: Path) -> Path:
    """Garante que textos abertos como .txt sejam salvos como Markdown."""
    if path.suffix.lower() not in MARKDOWN_SUFFIXES:
        return path.with_suffix(".md")
    return path


def needs_markdown_save_confirmation(path: Path | None) -> bool:
    return path is not None and path.suffix.lower() not in MARKDOWN_SUFFIXES


class MarkdownEditor(QTextEdit):
    """Editor textual com continuação automática de listas/citações."""

    def wheelEvent(self, event) -> None:  # type: ignore[override]
        if event.modifiers() & Qt.KeyboardModifier.ControlModifier:
            self.zoomIn(1 if event.angleDelta().y() > 0 else -1)
            event.accept()
            return
        super().wheelEvent(event)

    def keyPressEvent(self, event) -> None:  # type: ignore[override]
        if event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
            cursor = self.textCursor()
            block_text = cursor.block().text()
            match = re.match(r"^(\s*)((?:[-*+]\s+)|(?:>\s*)|(?:\d+\.\s+))", block_text)
            if match:
                indent, marker = match.groups()
                remainder = block_text[match.end() :].strip()
                if not remainder:
                    cursor.movePosition(cursor.MoveOperation.StartOfBlock)
                    cursor.movePosition(cursor.MoveOperation.EndOfBlock, cursor.MoveMode.KeepAnchor)
                    cursor.removeSelectedText()
                    self.setTextCursor(cursor)
                    return

                if re.match(r"\d+\.\s+", marker):
                    marker = f"{int(marker.split('.')[0]) + 1}. "
                cursor.insertText(f"\n{indent}{marker}")
                return
        super().keyPressEvent(event)


class ZoomTextEdit(QTextEdit):
    def wheelEvent(self, event) -> None:  # type: ignore[override]
        if event.modifiers() & Qt.KeyboardModifier.ControlModifier:
            self.zoomIn(1 if event.angleDelta().y() > 0 else -1)
            event.accept()
            return
        super().wheelEvent(event)


class ZoomTextBrowser(QTextBrowser):
    def wheelEvent(self, event) -> None:  # type: ignore[override]
        if event.modifiers() & Qt.KeyboardModifier.ControlModifier:
            self.zoomIn(1 if event.angleDelta().y() > 0 else -1)
            event.accept()
            return
        super().wheelEvent(event)


class SaveAsButton(QToolButton):
    def __init__(self, parent: QWidget, default_callback, popup_callback, hide_callback) -> None:  # type: ignore[no-untyped-def]
        super().__init__(parent)
        self.default_callback = default_callback
        self.popup_callback = popup_callback
        self.hide_callback = hide_callback

    def enterEvent(self, event) -> None:  # type: ignore[override]
        super().enterEvent(event)
        QTimer.singleShot(420, self.show_popup_if_hovered)

    def leaveEvent(self, event) -> None:  # type: ignore[override]
        super().leaveEvent(event)
        QTimer.singleShot(140, self.hide_callback)

    def mousePressEvent(self, event) -> None:  # type: ignore[override]
        if event.button() == Qt.MouseButton.RightButton:
            self.default_callback()
            event.accept()
            return
        super().mousePressEvent(event)

    def show_popup_if_hovered(self) -> None:
        if self.underMouse():
            self.popup_callback(self)

    def set_popup_active(self, active: bool) -> None:
        self.setProperty("popupActive", active)
        self.style().unpolish(self)
        self.style().polish(self)


class SaveAsFormatPopup(QFrame):
    def __init__(self, parent: QWidget, callback) -> None:  # type: ignore[no-untyped-def]
        super().__init__(parent, Qt.WindowType.Tool | Qt.WindowType.FramelessWindowHint | Qt.WindowType.NoDropShadowWindowHint)
        self.callback = callback
        self.anchor_button: SaveAsButton | None = None
        self.buttons: list[QPushButton] = []
        self.animation = QPropertyAnimation(self, b"geometry", self)
        self.animation.setDuration(130)
        self.animation.setEasingCurve(QEasingCurve.Type.OutCubic)
        self.setObjectName("saveAsPopup")
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating, True)
        self.setFixedWidth(202)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(6, 6, 6, 6)
        layout.setSpacing(2)
        widths = {"md": 43, "pdf": 43, "html": 55, "txt": 43}
        for fmt in ("md", "pdf", "html", "txt"):
            button = QPushButton(fmt.upper())
            button.setObjectName("saveAsFormatButton")
            button.setFixedSize(widths[fmt], 28)
            button.setFocusPolicy(Qt.FocusPolicy.NoFocus)
            button.clicked.connect(lambda checked=False, fmt=fmt: self.choose(fmt))
            layout.addWidget(button)
            self.buttons.append(button)

    def set_formats(self, formats: list[tuple[str, str]]) -> None:
        for button, (fmt, label) in zip(self.buttons, formats, strict=True):
            button.setText(label)
            button.setProperty("format", fmt)

    def choose(self, fmt: str) -> None:
        sender = self.sender()
        if isinstance(sender, QPushButton):
            fmt = sender.property("format") or fmt
        self.hide()
        self.callback(str(fmt))

    def leaveEvent(self, event) -> None:  # type: ignore[override]
        super().leaveEvent(event)
        QTimer.singleShot(140, self.hide_if_unhovered)

    def hide_if_unhovered(self) -> None:
        if self.underMouse() or (self.anchor_button is not None and self.anchor_button.underMouse()):
            return
        self.hide()

    def show_below(self, button: QToolButton) -> None:
        if isinstance(self.anchor_button, SaveAsButton):
            self.anchor_button.set_popup_active(False)
        self.anchor_button = button if isinstance(button, SaveAsButton) else None
        if self.anchor_button is not None:
            self.anchor_button.set_popup_active(True)
        width = self.sizeHint().width()
        height = self.sizeHint().height()
        center = button.mapToGlobal(QPoint(button.width() // 2, button.height()))
        x = center.x() - width // 2
        start = QRect(x, center.y() + 2, width, height)
        end = QRect(x, center.y() + 6, width, height)
        self.setGeometry(start)
        self.show()
        self.raise_()
        self.animation.stop()
        self.animation.setStartValue(start)
        self.animation.setEndValue(end)
        self.animation.start()

    def paintEvent(self, event) -> None:  # type: ignore[override]
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        rect = self.rect().adjusted(0, 0, -1, -1)
        painter.setBrush(QColor("#252525"))
        painter.setPen(QPen(QColor("#3a3a3a"), 1))
        painter.drawRoundedRect(rect, 8, 8)

    def hideEvent(self, event) -> None:  # type: ignore[override]
        if self.anchor_button is not None:
            self.anchor_button.set_popup_active(False)
            self.anchor_button = None
        super().hideEvent(event)


class TitleBar(QWidget):
    def __init__(self, window: QMainWindow, actions_toolbar: QToolBar) -> None:
        super().__init__(window)
        self.window = window
        self.drag_start: QPoint | None = None
        self.setObjectName("titleBar")
        self.setFixedHeight(50)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(6, 6, 6, 6)
        layout.setSpacing(8)
        layout.addWidget(actions_toolbar, 1)
        layout.addStretch()
        layout.addWidget(self.window_button("minimize", self.window.showMinimized, "Minimizar"))
        layout.addWidget(self.window_button("maximize", self.toggle_maximized, "Maximizar"))
        layout.addWidget(self.window_button("close", self.window.close, "Fechar", close=True))

    def window_button(self, kind: str, callback, tooltip: str, *, close: bool = False) -> QPushButton:  # type: ignore[no-untyped-def]
        button = QPushButton()
        button.setObjectName("closeButton" if close else "windowButton")
        button.setIcon(window_control_icon(kind))
        button.setIconSize(QSize(20, 20))
        button.setFixedSize(42, 32)
        button.setToolTip(tooltip)
        button.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        button.clicked.connect(callback)
        return button

    def toggle_maximized(self) -> None:
        if self.window.isMaximized():
            self.window.showNormal()
        else:
            self.window.showMaximized()

    def mouseDoubleClickEvent(self, event) -> None:  # type: ignore[override]
        if event.button() == Qt.MouseButton.LeftButton:
            self.toggle_maximized()
            event.accept()
            return
        super().mouseDoubleClickEvent(event)

    def mousePressEvent(self, event) -> None:  # type: ignore[override]
        if event.button() == Qt.MouseButton.LeftButton:
            self.drag_start = event.globalPosition().toPoint() - self.window.frameGeometry().topLeft()
            event.accept()
            return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event) -> None:  # type: ignore[override]
        if self.drag_start is not None and event.buttons() & Qt.MouseButton.LeftButton:
            global_pos = event.globalPosition().toPoint()
            screen = QApplication.screenAt(global_pos) or QApplication.primaryScreen()
            if self.window.isMaximized():
                if screen and global_pos.y() <= screen.availableGeometry().top() + 2:
                    event.accept()
                    return
                normal_geometry = self.window.normalGeometry()
                restored_size = normal_geometry.size() if normal_geometry.isValid() else QSize(980, 680)
                if screen and restored_size.width() >= screen.availableGeometry().width():
                    restored_size = QSize(980, min(680, screen.availableGeometry().height()))
                self.window.showNormal()
                self.window.resize(restored_size)
                self.drag_start = QPoint(restored_size.width() // 2, 20)
            elif screen and global_pos.y() <= screen.availableGeometry().top() + 2:
                self.window.showMaximized()
                self.drag_start = None
                event.accept()
                return
            self.window.move(global_pos - self.drag_start)
            event.accept()
            return
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event) -> None:  # type: ignore[override]
        self.drag_start = None
        super().mouseReleaseEvent(event)


class MainWindow(QMainWindow):
    def __init__(self, file_path: str | None = None) -> None:
        super().__init__()
        load_app_fonts()
        self.current_file: Path | None = Path(file_path) if file_path else None
        self.mode = ViewMode.SPLIT
        self._syncing = False
        self.pending_marks: list[str] = []
        self.save_as_popup = SaveAsFormatPopup(self, self.save_file_as_format)

        self.setWindowFlags(Qt.WindowType.FramelessWindowHint | Qt.WindowType.Window)
        self.setWindowTitle("MarcaNotas")
        icon_path = app_icon_path()
        if icon_path.exists():
            self.setWindowIcon(QIcon(str(icon_path)))
        self.resize(980, 680)
        self.setStyleSheet(STYLE)

        self.editor = MarkdownEditor()
        self.editor.setObjectName("markdownEditor")
        self.editor.setAcceptRichText(False)
        self.editor.setFont(QFont("Roboto", 11))
        self.editor.textChanged.connect(self.refresh_preview)

        self.preview = ZoomTextBrowser()
        self.preview.setObjectName("markdownPreview")
        self.preview.setOpenExternalLinks(True)

        self.focus_editor = ZoomTextEdit()
        self.focus_editor.setObjectName("focusEditor")
        self.focus_editor.setAcceptRichText(True)
        self.focus_editor.setFont(QFont("Roboto", 12))
        self.focus_editor.textChanged.connect(self.sync_focus_to_editor)

        self.splitter = QSplitter(Qt.Orientation.Horizontal)
        self.splitter.setObjectName("workspaceSplitter")
        self.splitter.addWidget(self.editor)
        self.splitter.addWidget(self.preview)
        self.splitter.setSizes([540, 560])

        shell = QWidget()
        shell.setObjectName("appShell")
        layout = QVBoxLayout(shell)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        layout.addWidget(TitleBar(self, self.create_actions_toolbar()))
        body = QWidget()
        body.setObjectName("appBody")
        body_layout = QVBoxLayout(body)
        body_layout.setContentsMargins(6, 0, 6, 6)
        body_layout.setSpacing(4)
        body_layout.addWidget(self.create_markdown_toolbar())
        body_layout.addWidget(self.splitter, 1)
        body_layout.addWidget(self.focus_editor, 1)
        layout.addWidget(body, 1)
        self.setCentralWidget(shell)

        self.load_initial_text()
        self.apply_mode()
        self.editor.setFocus(Qt.FocusReason.OtherFocusReason)

    def create_actions_toolbar(self) -> QToolBar:
        toolbar = QToolBar("Arquivo")
        toolbar.setObjectName("actionsToolbar")
        toolbar.setMovable(False)
        toolbar.setFloatable(False)
        toolbar.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        toolbar.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)

        open_action = QAction("Abrir", self)
        open_action.setIcon(line_icon("open"))
        open_action.setShortcut(QKeySequence.StandardKey.Open)
        open_action.setText("Abrir")
        open_action.setToolTip(self.action_tip("Abrir", "Ctrl+O"))
        open_action.triggered.connect(self.open_file)
        toolbar.addAction(open_action)

        self.save_action = QAction("Salvar", self)
        self.save_action.setIcon(line_icon("save"))
        self.save_action.setShortcut(QKeySequence.StandardKey.Save)
        self.save_action.setToolTip(self.action_tip("Salvar", "Ctrl+S"))
        self.save_action.triggered.connect(self.save_file)

        self.save_as_action = QAction("Salvar como", self)
        self.save_as_action.setShortcut(QKeySequence("Ctrl+Shift+S"))
        self.save_as_action.setToolTip(self.action_tip("Salvar como", "Ctrl+Shift+S"))
        self.save_as_action.triggered.connect(self.save_file_as)
        self.addAction(self.save_as_action)

        save_button = QToolButton()
        save_button.setText("Salvar")
        save_button.setDefaultAction(self.save_action)
        save_button.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
        save_button.setToolTip(self.action_tip("Salvar", "Ctrl+S"))
        save_button.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        toolbar.addWidget(save_button)

        save_as_button = SaveAsButton(self, self.save_file_as, self.show_save_as_popup, self.hide_save_as_popup_if_unhovered)
        save_as_button.setText("Salvar como")
        save_as_button.setIcon(line_icon("save_as"))
        save_as_button.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
        save_as_button.setToolTip(self.action_tip("Salvar como", "Ctrl+Shift+S"))
        save_as_button.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        save_as_button.clicked.connect(self.save_file_as)
        toolbar.addWidget(save_as_button)

        return toolbar

    def create_markdown_toolbar(self) -> QToolBar:
        toolbar = QToolBar("Markdown")
        toolbar.setObjectName("markdownToolbar")
        toolbar.setMovable(False)
        toolbar.setFloatable(False)
        toolbar.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        toolbar.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)

        self.heading_box = QToolButton()
        self.heading_box.setObjectName("headingButton")
        self.heading_box.setText("H0")
        self.heading_box.setIcon(heading_icon("H0"))
        self.heading_box.setIconSize(QSize(32, 32))
        self.heading_box.setFixedSize(30, 26)
        self.heading_box.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.heading_box.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        self.heading_box.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonIconOnly)
        self.heading_box.setToolTip(self.action_tip("Nível de título"))
        heading_menu = QMenu(self)
        heading_menu.setObjectName("headingMenu")
        heading_menu.setFixedWidth(44)
        for index, label in enumerate(["H0", "H1", "H2", "H3", "H4", "H5", "H6"]):
            action = QAction(label, self)
            action.triggered.connect(lambda checked=False, index=index, label=label: self.select_heading(index, label))
            heading_menu.addAction(action)
        self.heading_box.setMenu(heading_menu)
        toolbar.addWidget(self.heading_box)

        self.bold_action = QAction("", self)
        self.bold_action.setIcon(line_icon("bold", "#eeeeee"))
        self.bold_action.setShortcut(QKeySequence.StandardKey.Bold)
        self.bold_action.setCheckable(True)
        self.bold_action.setToolTip(self.action_tip("Negrito", "Ctrl+B"))
        self.bold_action.triggered.connect(lambda checked=False: self.toggle_inline("**", self.bold_action))
        toolbar.addAction(self.bold_action)
        self.fit_markdown_button(toolbar, self.bold_action)

        self.italic_action = QAction("", self)
        self.italic_action.setIcon(line_icon("italic", "#eeeeee"))
        self.italic_action.setShortcut(QKeySequence.StandardKey.Italic)
        self.italic_action.setCheckable(True)
        self.italic_action.setToolTip(self.action_tip("Itálico", "Ctrl+I"))
        self.italic_action.triggered.connect(lambda checked=False: self.toggle_inline("*", self.italic_action))
        toolbar.addAction(self.italic_action)
        self.fit_markdown_button(toolbar, self.italic_action)

        self.code_action = QAction("", self)
        self.code_action.setIcon(line_icon("inline", "#ffffff"))
        self.code_action.setCheckable(True)
        self.code_action.setToolTip(self.action_tip("Inline"))
        self.code_action.triggered.connect(lambda checked=False: self.toggle_inline("`", self.code_action))
        toolbar.addAction(self.code_action)
        self.fit_markdown_button(toolbar, self.code_action)

        quote = QAction("", self)
        quote.setIcon(line_icon("quote", "#eeeeee"))
        quote.setToolTip(self.action_tip("Citação"))
        quote.triggered.connect(lambda checked=False: self.toggle_line_prefix("> "))
        toolbar.addAction(quote)
        self.fit_markdown_button(toolbar, quote)

        self.list_action = QAction("", self)
        self.list_action.setIcon(line_icon("list", "#eeeeee"))
        self.list_action.setToolTip(self.action_tip("Lista"))
        self.list_action.triggered.connect(lambda checked=False: self.toggle_line_prefix("- "))
        toolbar.addAction(self.list_action)
        self.fit_markdown_button(toolbar, self.list_action)

        self.code_block_action = QAction("", self)
        self.code_block_action.setIcon(line_icon("codeblock", "#eeeeee"))
        self.code_block_action.setToolTip(self.action_tip("Bloco de código"))
        self.code_block_action.triggered.connect(self.toggle_code_block)
        toolbar.addAction(self.code_block_action)
        self.fit_markdown_button(toolbar, self.code_block_action)

        toolbar.addSeparator()
        self.mode_action = QAction("Modo", self)
        self.mode_action.setIcon(line_icon("split"))
        self.mode_action.setShortcut("Ctrl+Tab")
        self.mode_action.setToolTip(self.action_tip("Alternar modo", "Ctrl+Tab"))
        self.mode_action.triggered.connect(self.cycle_mode)
        toolbar.addAction(self.mode_action)

        return toolbar

    @staticmethod
    def fit_markdown_button(toolbar: QToolBar, action: QAction) -> None:
        button = toolbar.widgetForAction(action)
        if isinstance(button, QToolButton):
            button.setFixedSize(30, 26)
            button.setFocusPolicy(Qt.FocusPolicy.NoFocus)
            if not action.icon().isNull():
                button.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonIconOnly)
                button.setIconSize(QSize(30, 30))
                button.setObjectName("markdownIconButton")

    def select_heading(self, index: int, label: str) -> None:
        self.heading_box.setText(label)
        self.heading_box.setIcon(heading_icon(label))
        self.apply_heading(index)

    @staticmethod
    def action_tip(label: str, shortcut: str | None = None) -> str:
        if not shortcut:
            return label
        return f"<b>{label}</b><br><span style='color:#8b96ad'>{shortcut}</span>"

    def load_initial_text(self) -> None:
        if self.current_file and self.current_file.exists():
            self.editor.setPlainText(self.current_file.read_text(encoding="utf-8"))
            self.update_window_title()
        else:
            self.editor.setPlainText("# Nova nota\n\nEscreva seu Markdown aqui.")
        self.refresh_preview()

    def refresh_preview(self) -> None:
        if self._syncing:
            return
        self.preview.setHtml(render_markdown(self.editor.toPlainText()))
        if not self.focus_editor.hasFocus() and self.focus_editor.toMarkdown() != self.editor.toPlainText():
            self._syncing = True
            self.focus_editor.blockSignals(True)
            self.focus_editor.setMarkdown(self.editor.toPlainText())
            self.focus_editor.blockSignals(False)
            self._syncing = False

    def sync_focus_to_editor(self) -> None:
        if self._syncing:
            return
        markdown = self.focus_editor.toMarkdown()
        if self.editor.toPlainText() == markdown:
            return
        self._syncing = True
        self.editor.blockSignals(True)
        self.editor.setPlainText(markdown)
        self.editor.blockSignals(False)
        self.preview.setHtml(render_markdown(markdown))
        self._syncing = False

    def active_text_edit(self) -> QTextEdit:
        return self.focus_editor if self.mode == ViewMode.FOCUS else self.editor

    def cycle_mode(self) -> None:
        self.mode = next_mode(self.mode)
        self.apply_mode()

    def apply_mode(self) -> None:
        self.splitter.setVisible(self.mode != ViewMode.FOCUS)
        self.editor.setVisible(self.mode in (ViewMode.SPLIT, ViewMode.EDITOR))
        self.preview.setVisible(self.mode == ViewMode.SPLIT)
        self.focus_editor.setVisible(self.mode == ViewMode.FOCUS)
        labels = {ViewMode.SPLIT: "Dividido", ViewMode.EDITOR: "Editor", ViewMode.FOCUS: "Leitura editável"}
        icons = {ViewMode.SPLIT: "split", ViewMode.EDITOR: "editor", ViewMode.FOCUS: "focus"}
        self.mode_action.setIcon(line_icon(icons[self.mode]))
        self.mode_action.setText(f"Modo: {labels[self.mode]}")
        self.mode_action.setToolTip(self.action_tip(f"Modo atual: {labels[self.mode]}", "Ctrl+Tab"))
        self.update_header_metadata()

    def open_file(self) -> None:
        name, _ = QFileDialog.getOpenFileName(
            self,
            "Abrir nota",
            "",
            "Notas (*.md *.markdown *.txt);;Markdown (*.md *.markdown);;Texto (*.txt);;Todos (*.*)",
        )
        if not name:
            return
        self.current_file = Path(name)
        self.editor.setPlainText(self.current_file.read_text(encoding="utf-8"))
        self.update_window_title()

    def save_file(self) -> None:
        if self.current_file is None:
            self.save_file_as()
            return
        if needs_markdown_save_confirmation(self.current_file):
            target = save_path_for_markdown(self.current_file)
            answer = QMessageBox.question(
                self,
                "Salvar como Markdown",
                f"O arquivo original é '{self.current_file.suffix or 'sem extensão'}'.\n"
                f"O salvamento rápido criará '{target.name}' e passará a salvar nele.",
            )
            if answer != QMessageBox.StandardButton.Yes:
                return
        self.write_current_file(save_path_for_markdown(self.current_file))

    def save_file_as(self) -> None:
        self.save_file_as_format("md")

    def show_save_as_popup(self, button: QToolButton) -> None:
        self.save_as_popup.set_formats(self.save_as_formats())
        self.save_as_popup.show_below(button)

    def hide_save_as_popup_if_unhovered(self) -> None:
        self.save_as_popup.hide_if_unhovered()

    def save_as_formats(self) -> list[tuple[str, str]]:
        return [("md", "MD"), ("pdf", "PDF"), ("html", "HTML"), ("txt", "TXT")]

    def save_file_as_format(self, fmt: str) -> None:
        path = self.default_export_path(fmt)
        filters = self.save_dialog_filters(fmt)
        selected_filter = self.save_filter_for(fmt)
        name, selected_filter = QFileDialog.getSaveFileName(
            self,
            f"Salvar como {fmt.upper()}",
            str(path),
            filters,
            selected_filter,
        )
        if not name:
            return

        target = Path(name)
        fmt = self.format_from_path_or_filter(target, selected_filter, fmt)
        if fmt == "md":
            self.write_current_file(save_path_for_markdown(target))
        else:
            if target.suffix.lower() != f".{fmt}":
                target = target.with_suffix(f".{fmt}")
            self.write_export(target, fmt)

    @staticmethod
    def save_filter_for(fmt: str) -> str:
        return {
            "md": "Markdown (*.md)",
            "pdf": "PDF (*.pdf)",
            "html": "HTML (*.html)",
            "txt": "Texto (*.txt)",
        }[fmt]

    @staticmethod
    def save_dialog_filters(default_fmt: str) -> str:
        filters = [
            MainWindow.save_filter_for("md"),
            MainWindow.save_filter_for("pdf"),
            MainWindow.save_filter_for("html"),
            MainWindow.save_filter_for("txt"),
            "Todos (*.*)",
        ]
        default_filter = MainWindow.save_filter_for(default_fmt)
        filters.remove(default_filter)
        return ";;".join([default_filter, *filters])

    @staticmethod
    def format_from_path_or_filter(path: Path, selected_filter: str, default_fmt: str) -> str:
        suffix_formats = {
            ".md": "md",
            ".markdown": "md",
            ".pdf": "pdf",
            ".html": "html",
            ".htm": "html",
            ".txt": "txt",
        }
        suffix = path.suffix.lower()
        if suffix in suffix_formats:
            return suffix_formats[suffix]
        if "PDF" in selected_filter:
            return "pdf"
        if "HTML" in selected_filter:
            return "html"
        if "Texto" in selected_filter:
            return "txt"
        if "Markdown" in selected_filter:
            return "md"
        return default_fmt

    def default_export_path(self, fmt: str) -> Path:
        if self.current_file:
            return self.current_file.with_suffix(f".{fmt}")
        return Path(f"nota.{fmt}")

    def write_export(self, path: Path, fmt: str) -> None:
        if fmt == "pdf":
            self.write_pdf_export(path)
        elif fmt == "html":
            path.write_text(render_markdown(self.editor.toPlainText()), encoding="utf-8")
        else:
            path.write_text(self.editor.toPlainText(), encoding="utf-8")

    def write_pdf_export(self, path: Path) -> None:
        writer = QPdfWriter(str(path))
        writer.setPageSize(QPageSize(QPageSize.PageSizeId.A4))
        document = QTextDocument()
        document.setHtml(render_markdown(self.editor.toPlainText()))
        document.print_(writer)

    def write_current_file(self, path: Path) -> None:
        self.current_file = path
        self.current_file.write_text(self.editor.toPlainText(), encoding="utf-8")
        self.update_window_title()

    def update_window_title(self) -> None:
        if self.current_file:
            self.setWindowTitle(f"MarcaNotas - {self.current_file.name}")
        else:
            self.setWindowTitle("MarcaNotas")
        self.update_header_metadata()

    def update_header_metadata(self) -> None:
        return

    def toggle_inline(self, marker: str, action: QAction) -> None:
        if self.mode == ViewMode.FOCUS:
            self.toggle_rich_format(marker, action)
            return
        editor = self.editor
        cursor = editor.textCursor()
        if cursor.hasSelection():
            text = cursor.selectedText().replace("\u2029", "\n")
            if text.startswith(marker) and text.endswith(marker):
                cursor.insertText(text[len(marker) : -len(marker)])
            elif self.remove_surrounding_marker(cursor, marker):
                pass
            else:
                cursor.insertText(f"{marker}{text}{marker}")
            action.setChecked(False)
            editor.setFocus()
            return

        if marker in self.pending_marks:
            cursor.insertText(marker)
            self.pending_marks.remove(marker)
            action.setChecked(False)
        else:
            cursor.insertText(marker)
            self.pending_marks.append(marker)
            action.setChecked(True)
        editor.setTextCursor(cursor)
        editor.setFocus()

    def remove_surrounding_marker(self, cursor, marker: str) -> bool:  # type: ignore[no-untyped-def]
        start = cursor.selectionStart()
        end = cursor.selectionEnd()
        text = self.editor.toPlainText()
        if text[start - len(marker) : start] != marker or text[end : end + len(marker)] != marker:
            return False
        selected = text[start:end]
        cursor.setPosition(start - len(marker))
        cursor.setPosition(end + len(marker), cursor.MoveMode.KeepAnchor)
        cursor.insertText(selected)
        return True

    def toggle_rich_format(self, marker: str, action: QAction) -> None:
        fmt = QTextCharFormat()
        if marker == "**":
            active = self.focus_editor.fontWeight() >= int(QFont.Weight.Bold)
            fmt.setFontWeight(QFont.Weight.Normal if active else QFont.Weight.Bold)
            action.setChecked(not active)
        elif marker == "*":
            active = self.focus_editor.fontItalic()
            fmt.setFontItalic(not active)
            action.setChecked(not active)
        else:
            active = self.focus_editor.currentFont().family() == "Cascadia Mono"
            fmt.setFontFamily("Segoe UI" if active else "Cascadia Mono")
            fmt.setBackground(Qt.GlobalColor.transparent)
            action.setChecked(not active)
        self.focus_editor.mergeCurrentCharFormat(fmt)
        self.focus_editor.setFocus()

    def apply_heading(self, index: int) -> None:
        if self.mode == ViewMode.FOCUS:
            self.apply_rich_heading(index)
            return
        cursor = self.editor.textCursor()
        cursor.movePosition(cursor.MoveOperation.StartOfBlock)
        cursor.movePosition(cursor.MoveOperation.EndOfBlock, cursor.MoveMode.KeepAnchor)
        text = re.sub(r"^#{1,6}\s+", "", cursor.selectedText())
        cursor.insertText(text if index == 0 else f"{'#' * index} {text}")
        self.editor.setFocus()

    def apply_rich_heading(self, index: int) -> None:
        cursor = self.focus_editor.textCursor()
        block = QTextBlockFormat()
        block.setHeadingLevel(min(index, 6))
        cursor.mergeBlockFormat(block)
        char_format = QTextCharFormat()
        sizes = {0: 12, 1: 24, 2: 21, 3: 18, 4: 16, 5: 14, 6: 13}
        char_format.setFontPointSize(sizes[index])
        char_format.setFontWeight(QFont.Weight.Bold if index else QFont.Weight.Normal)
        cursor.select(cursor.SelectionType.BlockUnderCursor)
        cursor.mergeCharFormat(char_format)
        self.focus_editor.setTextCursor(cursor)
        self.focus_editor.setFocus()

    def toggle_line_prefix(self, prefix: str) -> None:
        editor = self.active_text_edit()
        if editor is self.focus_editor:
            cursor = editor.textCursor()
            cursor.movePosition(cursor.MoveOperation.StartOfBlock)
            cursor.insertText(prefix)
            editor.setFocus()
            return

        cursor = self.editor.textCursor()
        start = cursor.selectionStart()
        end = cursor.selectionEnd()
        cursor.setPosition(start)
        while True:
            cursor.movePosition(cursor.MoveOperation.StartOfBlock)
            cursor.movePosition(cursor.MoveOperation.EndOfBlock, cursor.MoveMode.KeepAnchor)
            text = cursor.selectedText()
            cursor.insertText(text[len(prefix) :] if text.startswith(prefix) else prefix + text)
            end += -len(prefix) if text.startswith(prefix) else len(prefix)
            if cursor.position() >= end or not cursor.movePosition(cursor.MoveOperation.NextBlock):
                break
        self.editor.setFocus()

    def toggle_code_block(self) -> None:
        self.cancel_pending_inline("`", self.code_action)
        editor = self.editor if self.mode != ViewMode.FOCUS else self.focus_editor
        cursor = editor.textCursor()
        text = cursor.selectedText().replace("\u2029", "\n") if cursor.hasSelection() else ""
        if text.startswith("```") and text.endswith("```"):
            cursor.insertText(text.strip("`\n"))
        else:
            cursor.insertText(f"```\n{text}\n```")
        editor.setFocus()

    def cancel_pending_inline(self, marker: str, action: QAction) -> None:
        if marker not in self.pending_marks:
            return
        self.pending_marks.remove(marker)
        action.setChecked(False)
        cursor = self.editor.textCursor()
        text = self.editor.toPlainText()
        position = cursor.position()
        start = position - len(marker)
        if start >= 0 and text[start:position] == marker:
            cursor.setPosition(start)
            cursor.setPosition(position, cursor.MoveMode.KeepAnchor)
            cursor.removeSelectedText()
            self.editor.setTextCursor(cursor)


STYLE = """
QMainWindow, QWidget#appShell {
    background: #1f1f1f;
    color: #d7d7d7;
    font-family: 'Roboto', 'Segoe UI Variable', 'Segoe UI';
}
QWidget#titleBar {
    background: #1f1f1f;
    border-bottom: 1px solid #2a2a2a;
}
QToolBar {
    background: #252525;
    border: 1px solid #343434;
    border-radius: 9px;
    spacing: 3px;
    padding: 3px;
}
QToolBar#actionsToolbar {
    background: transparent;
    border: 0;
    border-radius: 0;
}
QToolBar#markdownToolbar {
    padding-left: 8px;
}
QToolBar::separator {
    background: #3a3a3a;
    width: 1px;
    margin: 3px 5px;
}
QToolButton {
    background: transparent;
    color: #d0d0d0;
    border: 1px solid transparent;
    border-radius: 7px;
    padding: 4px 7px;
    font-size: 12px;
    font-weight: 600;
    min-height: 18px;
}
QToolButton:hover {
    background: #303030;
    border-color: #3f3f3f;
    color: #ffffff;
}
QToolButton[popupActive="true"] {
    background: #303030;
    border-color: #4a4a4a;
    color: #ffffff;
}
QToolButton:pressed {
    background: #3a3a3a;
    border-color: #4a4a4a;
}
QToolButton:checked {
    background: #383838;
    border-color: #5a5a5a;
    color: #ffffff;
}
QToolButton:disabled {
    color: #666666;
}
QToolButton:focus {
    border-color: #6a6a6a;
}
QToolButton::menu-indicator { image: none; width: 0; }
QToolButton::menu-button { width: 0; border: none; }
QPushButton#windowButton, QPushButton#closeButton {
    background: transparent;
    color: #d7d7d7;
    border: 1px solid transparent;
    border-radius: 6px;
    font-size: 18px;
}
QPushButton#windowButton:hover {
    background: #303030;
    border-color: #3f3f3f;
}
QPushButton#closeButton:hover {
    background: #5f1f2a;
    border-color: #7f2a38;
    color: #ffffff;
}
QToolButton#headingButton {
    padding: 0;
    text-align: center;
}
QToolButton#markdownIconButton {
    padding: 0;
}
QTextEdit, QTextBrowser {
    background: #1b1b1b;
    color: #dcdcdc;
    border: 1px solid #303030;
    border-radius: 10px;
    padding: 12px;
}
QTextEdit:focus {
    border: 1px solid #555555;
    background: #1d1d1d;
}
QTextEdit {
    selection-background-color: #4b4b4b;
    selection-color: #ffffff;
}
QTextBrowser#markdownPreview {
    background: #1b1b1b;
    color: #dcdcdc;
}
QSplitter::handle {
    background: #2a2a2a;
    width: 3px;
    margin: 12px 4px;
    border-radius: 2px;
}
QSplitter::handle:hover {
    background: #4a4a4a;
}
QMenu {
    background: #252525;
    color: #d7d7d7;
    border: 1px solid #3a3a3a;
    border-radius: 9px;
    padding: 4px;
}
QMenu::item {
    padding: 5px 14px;
    border-radius: 6px;
}
QMenu::item:selected {
    background: #343434;
    color: #ffffff;
}
QMenu#headingMenu {
    padding: 3px;
}
QMenu#headingMenu::item {
    padding: 5px 8px;
    text-align: center;
}
QMenu::separator {
    height: 1px;
    background: #343434;
    margin: 4px 3px;
}
QFrame#saveAsPopup {
    background: transparent;
    border: 0;
    border-radius: 8px;
}
QPushButton#saveAsFormatButton {
    background: transparent;
    color: #d7d7d7;
    border: 1px solid transparent;
    border-radius: 5px;
    padding: 0;
    text-align: center;
    font-size: 12px;
    font-weight: 600;
}
QPushButton#saveAsFormatButton:hover {
    background: #343434;
    border-color: #464646;
    color: #ffffff;
}
QToolTip {
    background: #2a2a2a;
    color: #eeeeee;
    border: 1px solid #484848;
    border-radius: 7px;
    padding: 5px 7px;
}
QScrollBar:vertical {
    background: transparent;
    width: 8px;
    margin: 6px 2px 6px 0;
}
QScrollBar::handle:vertical {
    background: #4a4a4a;
    border-radius: 4px;
    min-height: 32px;
}
QScrollBar::handle:vertical:hover { background: #666666; }
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical,
QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {
    height: 0;
    background: transparent;
    border: none;
}
QScrollBar:horizontal {
    background: transparent;
    height: 8px;
    margin: 0 6px 2px 6px;
}
QScrollBar::handle:horizontal {
    background: #4a4a4a;
    border-radius: 4px;
    min-width: 32px;
}
QScrollBar::handle:horizontal:hover { background: #666666; }
QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal,
QScrollBar::add-page:horizontal, QScrollBar::sub-page:horizontal {
    width: 0;
    background: transparent;
    border: none;
}
"""


def run(argv: list[str]) -> int:
    set_windows_app_id()
    app = QApplication(argv)
    load_app_fonts()
    app.setFont(QFont("Roboto", 10))
    icon_path = app_icon_path()
    if icon_path.exists():
        app.setWindowIcon(QIcon(str(icon_path)))
    file_path = argv[1] if len(argv) > 1 else None
    window = MainWindow(file_path)
    window.show()
    return app.exec()
