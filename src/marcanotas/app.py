from __future__ import annotations

import re
from pathlib import Path

from PySide6.QtCore import QPointF, QRectF, QSize, QTimer, Qt
from PySide6.QtGui import (
    QAction,
    QColor,
    QFont,
    QIcon,
    QKeySequence,
    QPainter,
    QPainterPath,
    QPen,
    QPixmap,
    QTextBlockFormat,
    QTextCharFormat,
)
from PySide6.QtWidgets import (
    QApplication,
    QComboBox,
    QFileDialog,
    QMainWindow,
    QMenu,
    QMessageBox,
    QSplitter,
    QStyle,
    QStyleOptionComboBox,
    QTextBrowser,
    QTextEdit,
    QToolBar,
    QToolButton,
    QStylePainter,
    QVBoxLayout,
    QWidget,
)

from marcanotas.renderer import render_markdown
from marcanotas.view_modes import ViewMode, next_mode


MARKDOWN_SUFFIXES = {".md", ".markdown"}


def line_icon(kind: str, color: str = "#d0d0d0") -> QIcon:
    """Ícones vetoriais leves para manter o acabamento visual sem assets externos."""
    pixmap = QPixmap(22, 22)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    pen = QPen(QColor(color), 1.8, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin)
    painter.setPen(pen)
    painter.setBrush(Qt.BrushStyle.NoBrush)

    if kind == "open":
        painter.drawPath(_folder_path())
        painter.drawLine(QPointF(7, 12), QPointF(15, 12))
    elif kind == "save":
        painter.drawRoundedRect(QRectF(5, 4, 12, 14), 3, 3)
        painter.drawLine(QPointF(8, 4), QPointF(14, 4))
        painter.drawLine(QPointF(8, 14), QPointF(14, 14))
        painter.drawLine(QPointF(8, 17), QPointF(14, 17))
    elif kind == "split":
        painter.drawRoundedRect(QRectF(4, 5, 14, 12), 3, 3)
        painter.drawLine(QPointF(11, 6), QPointF(11, 16))
    elif kind == "editor":
        painter.drawRoundedRect(QRectF(5, 4, 12, 14), 3, 3)
        painter.drawLine(QPointF(8, 9), QPointF(14, 9))
        painter.drawLine(QPointF(8, 12), QPointF(13, 12))
    elif kind == "focus":
        painter.drawEllipse(QRectF(5, 5, 12, 12))
        painter.drawEllipse(QRectF(9, 9, 4, 4))
    elif kind == "list":
        painter.setBrush(QColor(color))
        painter.setPen(Qt.PenStyle.NoPen)
        for y in (6.5, 11, 15.5):
            painter.drawEllipse(QPointF(5.5, y), 1.45, 1.45)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.setPen(QPen(QColor(color), 1.45, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        for y in (6.5, 11, 15.5):
            painter.drawLine(QPointF(9.5, y), QPointF(17, y))
    elif kind == "codeblock":
        painter.setPen(QPen(QColor(color), 1.75, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        painter.drawLine(QPointF(8, 6.5), QPointF(4.8, 11))
        painter.drawLine(QPointF(4.8, 11), QPointF(8, 15.5))
        painter.drawLine(QPointF(14, 6.5), QPointF(17.2, 11))
        painter.drawLine(QPointF(17.2, 11), QPointF(14, 15.5))
        painter.drawLine(QPointF(12.5, 6), QPointF(9.5, 16))
    painter.end()
    return QIcon(pixmap)


def _folder_path() -> QPainterPath:
    path = QPainterPath()
    path.moveTo(4, 8)
    path.lineTo(9, 8)
    path.lineTo(11, 10)
    path.lineTo(18, 10)
    path.lineTo(16, 17)
    path.lineTo(4, 17)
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


class CenteredComboBox(QComboBox):
    def paintEvent(self, event) -> None:  # type: ignore[override]
        painter = QStylePainter(self)
        option = QStyleOptionComboBox()
        self.initStyleOption(option)
        text = option.currentText
        option.currentText = ""
        painter.drawComplexControl(QStyle.ComplexControl.CC_ComboBox, option)
        painter.drawText(self.rect().adjusted(0, 0, 0, -1), Qt.AlignmentFlag.AlignCenter, text)


class HoverMenuButton(QToolButton):
    def enterEvent(self, event) -> None:  # type: ignore[override]
        super().enterEvent(event)
        if self.menu() is not None:
            QTimer.singleShot(450, self.show_menu_if_hovered)

    def show_menu_if_hovered(self) -> None:
        if self.underMouse() and self.menu() is not None:
            self.showMenu()


class MainWindow(QMainWindow):
    def __init__(self, file_path: str | None = None) -> None:
        super().__init__()
        self.current_file: Path | None = Path(file_path) if file_path else None
        self.mode = ViewMode.SPLIT
        self._syncing = False
        self.pending_marks: list[str] = []

        self.setWindowTitle("MarcaNotas")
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
        layout.setContentsMargins(6, 6, 6, 6)
        layout.setSpacing(5)

        layout.addWidget(self.create_actions_toolbar())
        layout.addWidget(self.create_markdown_toolbar())
        layout.addWidget(self.splitter, 1)
        layout.addWidget(self.focus_editor, 1)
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

        save_as_action = QAction("Salvar como", self)
        save_as_action.setShortcut(QKeySequence("Ctrl+Shift+S"))
        save_as_action.setToolTip(self.action_tip("Salvar como", "Ctrl+Shift+S"))
        save_as_action.triggered.connect(self.save_file_as)
        self.addAction(save_as_action)

        save_menu = QMenu(self)
        save_menu.setToolTipsVisible(True)
        save_menu.addAction(save_as_action)

        save_button = HoverMenuButton()
        save_button.setText("Salvar")
        save_button.setDefaultAction(self.save_action)
        save_button.setMenu(save_menu)
        save_button.setPopupMode(QToolButton.ToolButtonPopupMode.DelayedPopup)
        save_button.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
        save_button.setToolTip(self.action_tip("Salvar", "Ctrl+S"))
        save_button.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        toolbar.addWidget(save_button)
        toolbar.addSeparator()

        self.mode_action = QAction("Modo", self)
        self.mode_action.setIcon(line_icon("split"))
        self.mode_action.setShortcut("Ctrl+Tab")
        self.mode_action.setToolTip(self.action_tip("Alternar modo", "Ctrl+Tab"))
        self.mode_action.triggered.connect(self.cycle_mode)
        toolbar.addAction(self.mode_action)

        return toolbar

    def create_markdown_toolbar(self) -> QToolBar:
        toolbar = QToolBar("Markdown")
        toolbar.setObjectName("markdownToolbar")
        toolbar.setMovable(False)
        toolbar.setFloatable(False)
        toolbar.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        toolbar.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)

        self.heading_box = CenteredComboBox()
        self.heading_box.setObjectName("headingBox")
        self.heading_box.addItems(["Padrão", "H1", "H2", "H3", "H4", "H5", "H6"])
        self.heading_box.setFixedSize(64, 26)
        self.heading_box.setToolTip(self.action_tip("Nível de título"))
        self.heading_box.activated.connect(self.apply_heading)
        toolbar.addWidget(self.heading_box)
        toolbar.addSeparator()

        self.bold_action = QAction("𝐁", self)
        self.bold_action.setShortcut(QKeySequence.StandardKey.Bold)
        self.bold_action.setCheckable(True)
        self.bold_action.setToolTip(self.action_tip("Negrito", "Ctrl+B"))
        self.bold_action.triggered.connect(lambda checked=False: self.toggle_inline("**", self.bold_action))
        toolbar.addAction(self.bold_action)
        self.fit_markdown_button(toolbar, self.bold_action)

        self.italic_action = QAction("𝑖", self)
        self.italic_action.setShortcut(QKeySequence.StandardKey.Italic)
        self.italic_action.setCheckable(True)
        self.italic_action.setToolTip(self.action_tip("Itálico", "Ctrl+I"))
        self.italic_action.triggered.connect(lambda checked=False: self.toggle_inline("*", self.italic_action))
        toolbar.addAction(self.italic_action)
        self.fit_markdown_button(toolbar, self.italic_action)

        self.code_action = QAction("‹›", self)
        self.code_action.setCheckable(True)
        self.code_action.setToolTip(self.action_tip("Inline"))
        self.code_action.triggered.connect(lambda checked=False: self.toggle_inline("`", self.code_action))
        toolbar.addAction(self.code_action)
        self.fit_markdown_button(toolbar, self.code_action)

        quote = QAction(">", self)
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

        return toolbar

    @staticmethod
    def fit_markdown_button(toolbar: QToolBar, action: QAction) -> None:
        button = toolbar.widgetForAction(action)
        if isinstance(button, QToolButton):
            button.setFixedSize(30, 26)
            button.setFocusPolicy(Qt.FocusPolicy.NoFocus)
            if not action.icon().isNull():
                button.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonIconOnly)
                button.setIconSize(QSize(18, 18))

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
        start = str(save_path_for_markdown(self.current_file)) if self.current_file else "nota.md"
        name, _ = QFileDialog.getSaveFileName(self, "Salvar Markdown como", start, "Markdown (*.md);;Todos (*.*)")
        if not name:
            return
        self.write_current_file(save_path_for_markdown(Path(name)))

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
QToolBar {
    background: #252525;
    border: 1px solid #343434;
    border-radius: 9px;
    spacing: 3px;
    padding: 3px;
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
QComboBox {
    background: #202020;
    color: #d7d7d7;
    border: 1px solid #343434;
    border-radius: 7px;
    padding: 0 8px 0 4px;
    margin-left: 4px;
    font-size: 12px;
    font-weight: 600;
    min-width: 46px;
    min-height: 18px;
    selection-background-color: #3a3a3a;
    selection-color: #ffffff;
    text-align: center;
}
QComboBox:hover, QComboBox:focus {
    background: #2b2b2b;
    border-color: #4a4a4a;
}
QComboBox::drop-down { border: 0; width: 10px; }
QComboBox::down-arrow { image: none; border: none; }
QComboBox QAbstractItemView {
    background: #252525;
    color: #d7d7d7;
    border: 1px solid #3a3a3a;
    border-radius: 8px;
    outline: 0;
    selection-background-color: #3a3a3a;
    selection-color: #ffffff;
    padding: 4px;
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
QMenu::separator {
    height: 1px;
    background: #343434;
    margin: 4px 3px;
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
    app = QApplication(argv)
    file_path = argv[1] if len(argv) > 1 else None
    window = MainWindow(file_path)
    window.show()
    return app.exec()
