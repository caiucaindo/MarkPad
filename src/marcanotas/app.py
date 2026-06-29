from __future__ import annotations

import re
from pathlib import Path

from PySide6.QtCore import QPointF, QRectF, QTimer, Qt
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
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QMenu,
    QMessageBox,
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


def line_icon(kind: str, color: str = "#d7e1ff") -> QIcon:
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
        self.resize(1120, 760)
        self.setStyleSheet(STYLE)

        self.editor = MarkdownEditor()
        self.editor.setObjectName("markdownEditor")
        self.editor.setAcceptRichText(False)
        self.editor.setFont(QFont("Cascadia Mono", 11))
        self.editor.textChanged.connect(self.refresh_preview)

        self.preview = ZoomTextBrowser()
        self.preview.setObjectName("markdownPreview")
        self.preview.setOpenExternalLinks(True)

        self.focus_editor = ZoomTextEdit()
        self.focus_editor.setObjectName("focusEditor")
        self.focus_editor.setAcceptRichText(True)
        self.focus_editor.setFont(QFont("Segoe UI", 12))
        self.focus_editor.textChanged.connect(self.sync_focus_to_editor)

        self.splitter = QSplitter(Qt.Orientation.Horizontal)
        self.splitter.setObjectName("workspaceSplitter")
        self.splitter.addWidget(self.editor)
        self.splitter.addWidget(self.preview)
        self.splitter.setSizes([540, 560])

        self.title_label = QLabel("MarcaNotas")
        self.title_label.setObjectName("titleLabel")
        self.subtitle_label = QLabel("Markdown limpo, preview ao vivo e foco sem distrações")
        self.subtitle_label.setObjectName("subtitleLabel")
        self.path_label = QLabel("Sem arquivo aberto")
        self.path_label.setObjectName("pathLabel")

        shell = QWidget()
        shell.setObjectName("appShell")
        layout = QVBoxLayout(shell)
        layout.setContentsMargins(18, 16, 18, 18)
        layout.setSpacing(12)

        header_widget = QWidget()
        header_widget.setObjectName("appHeader")
        header = QHBoxLayout()
        header.setContentsMargins(18, 14, 18, 14)
        header.setSpacing(18)

        title_stack = QVBoxLayout()
        title_stack.setContentsMargins(0, 0, 0, 0)
        title_stack.setSpacing(2)
        title_stack.addWidget(self.title_label)
        title_stack.addWidget(self.subtitle_label)
        header.addLayout(title_stack)
        header.addStretch()
        meta_stack = QVBoxLayout()
        meta_stack.setContentsMargins(0, 0, 0, 0)
        meta_stack.setSpacing(6)
        meta_stack.addWidget(self.path_label, alignment=Qt.AlignmentFlag.AlignRight)
        header.addLayout(meta_stack)
        header_widget.setLayout(header)
        layout.addWidget(header_widget)

        layout.addWidget(self.create_actions_toolbar())
        layout.addWidget(self.create_markdown_toolbar())
        layout.addWidget(self.splitter, 1)
        layout.addWidget(self.focus_editor, 1)
        self.setCentralWidget(shell)

        self.load_initial_text()
        self.apply_mode()

    def create_actions_toolbar(self) -> QToolBar:
        toolbar = QToolBar("Arquivo")
        toolbar.setObjectName("actionsToolbar")
        toolbar.setMovable(False)
        toolbar.setFloatable(False)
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
        toolbar.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextOnly)

        self.heading_box = QComboBox()
        self.heading_box.setObjectName("headingBox")
        self.heading_box.addItems(["Normal", "H1", "H2", "H3", "H4", "H5", "H6"])
        self.heading_box.setToolTip(self.action_tip("Nível de título"))
        self.heading_box.activated.connect(self.apply_heading)
        toolbar.addWidget(self.heading_box)
        toolbar.addSeparator()

        self.bold_action = QAction("B", self)
        self.bold_action.setShortcut(QKeySequence.StandardKey.Bold)
        self.bold_action.setCheckable(True)
        self.bold_action.setToolTip(self.action_tip("Negrito", "Ctrl+B"))
        self.bold_action.triggered.connect(lambda checked=False: self.toggle_inline("**", self.bold_action))
        toolbar.addAction(self.bold_action)

        self.italic_action = QAction("I", self)
        self.italic_action.setShortcut(QKeySequence.StandardKey.Italic)
        self.italic_action.setCheckable(True)
        self.italic_action.setToolTip(self.action_tip("Itálico", "Ctrl+I"))
        self.italic_action.triggered.connect(lambda checked=False: self.toggle_inline("*", self.italic_action))
        toolbar.addAction(self.italic_action)

        self.code_action = QAction("`", self)
        self.code_action.setCheckable(True)
        self.code_action.setToolTip(self.action_tip("Código inline"))
        self.code_action.triggered.connect(lambda checked=False: self.toggle_inline("`", self.code_action))
        toolbar.addAction(self.code_action)

        quote = QAction("❝", self)
        quote.setToolTip(self.action_tip("Citação"))
        quote.triggered.connect(lambda checked=False: self.toggle_line_prefix("> "))
        toolbar.addAction(quote)

        bullet = QAction("•", self)
        bullet.setToolTip(self.action_tip("Lista"))
        bullet.triggered.connect(lambda checked=False: self.toggle_line_prefix("- "))
        toolbar.addAction(bullet)

        code_block = QAction("</>", self)
        code_block.setToolTip(self.action_tip("Bloco de código"))
        code_block.triggered.connect(self.toggle_code_block)
        toolbar.addAction(code_block)

        return toolbar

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
        if self.current_file:
            self.path_label.setText(str(self.current_file))
            return
        self.path_label.setText("Rascunho local • salve como .md")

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
        editor = self.editor if self.mode != ViewMode.FOCUS else self.focus_editor
        cursor = editor.textCursor()
        text = cursor.selectedText().replace("\u2029", "\n") if cursor.hasSelection() else ""
        if text.startswith("```") and text.endswith("```"):
            cursor.insertText(text.strip("`\n"))
        else:
            cursor.insertText(f"```\n{text}\n```")
        editor.setFocus()


STYLE = """
QMainWindow, QWidget#appShell {
    background: #070a12;
    color: #dce7f8;
    font-family: 'Segoe UI Variable', 'Segoe UI';
}
QWidget#appHeader {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:1,
        stop:0 #111827, stop:.46 #111e35, stop:1 #142f3c);
    border: 1px solid rgba(149,163,184,.24);
    border-radius: 24px;
}
QLabel#titleLabel {
    color: #f8fbff;
    font-size: 26px;
    font-weight: 800;
    letter-spacing: -0.05em;
}
QLabel#subtitleLabel {
    color: rgba(220,231,248,.72);
    font-size: 13px;
    font-weight: 500;
}
QLabel#pathLabel {
    color: #aebad0;
    background: rgba(6,10,20,.48);
    border: 1px solid rgba(148,163,184,.18);
    border-radius: 12px;
    padding: 6px 10px;
    font-size: 12px;
    font-weight: 600;
}
QToolBar {
    background: rgba(13,18,30,.92);
    border: 1px solid rgba(148,163,184,.18);
    border-radius: 18px;
    spacing: 8px;
    padding: 7px;
}
QToolBar::separator {
    background: rgba(148,163,184,.22);
    width: 1px;
    margin: 6px 8px;
}
QToolButton {
    background: rgba(24,31,46,.84);
    color: #d9e4f5;
    border: 1px solid rgba(148,163,184,.18);
    border-radius: 12px;
    padding: 8px 12px;
    font-weight: 700;
    min-height: 22px;
}
QToolButton:hover {
    background: rgba(41,54,77,.96);
    border-color: rgba(94,234,212,.54);
    color: #f8fbff;
}
QToolButton:pressed {
    background: #0f766e;
    border-color: #2dd4bf;
    color: #ffffff;
}
QToolButton:checked {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #0f766e, stop:1 #2563eb);
    border-color: rgba(45,212,191,.72);
    color: #ffffff;
}
QToolButton:disabled {
    background: rgba(20,25,35,.46);
    color: rgba(174,186,208,.42);
    border-color: rgba(148,163,184,.10);
}
QToolButton:focus {
    border-color: #38bdf8;
}
QToolButton::menu-indicator {
    image: none;
    width: 0;
}
QToolButton::menu-button {
    width: 0;
    border: none;
}
QComboBox {
    background: rgba(24,31,46,.92);
    color: #edf4ff;
    border: 1px solid rgba(148,163,184,.18);
    border-radius: 12px;
    padding: 8px 30px 8px 12px;
    font-weight: 700;
    min-width: 96px;
    min-height: 22px;
    selection-background-color: #0f766e;
    selection-color: #ffffff;
}
QComboBox:hover {
    background: rgba(41,54,77,.96);
    border-color: rgba(56,189,248,.58);
}
QComboBox:focus {
    border-color: #38bdf8;
}
QComboBox::drop-down {
    border: 0;
    width: 26px;
}
QComboBox::down-arrow {
    image: none;
    border: none;
}
QComboBox QAbstractItemView {
    background: #111827;
    color: #dce7f8;
    border: 1px solid rgba(148,163,184,.22);
    border-radius: 12px;
    outline: 0;
    selection-background-color: #164e63;
    selection-color: #ffffff;
    padding: 6px;
}
QTextEdit, QTextBrowser {
    background: #0b1020;
    color: #dce7f8;
    border: 1px solid rgba(148,163,184,.16);
    border-radius: 22px;
    padding: 18px;
}
QTextEdit:focus {
    border: 1px solid rgba(45,212,191,.70);
    background: #0d1425;
}
QTextEdit {
    selection-background-color: #155e75;
    selection-color: #f8fbff;
}
QTextBrowser#markdownPreview {
    background: #0a0f1f;
    color: #dce7f8;
}
QSplitter::handle {
    background: rgba(148,163,184,.24);
    width: 5px;
    margin: 24px 5px;
    border-radius: 3px;
}
QSplitter::handle:hover {
    background: rgba(45,212,191,.62);
}
QMenu {
    background: #101827;
    color: #dce7f8;
    border: 1px solid rgba(148,163,184,.22);
    border-radius: 14px;
    padding: 7px;
}
QMenu::item {
    padding: 8px 20px;
    border-radius: 9px;
}
QMenu::item:selected {
    background: #164e63;
    color: #ffffff;
}
QMenu::separator {
    height: 1px;
    background: rgba(148,163,184,.18);
    margin: 6px 4px;
}
QToolTip {
    background: #0f172a;
    color: #edf4ff;
    border: 1px solid rgba(148,163,184,.28);
    border-radius: 10px;
    padding: 7px 9px;
}
QScrollBar:vertical {
    background: transparent;
    width: 10px;
    margin: 8px 3px 8px 0;
}
QScrollBar::handle:vertical {
    background: rgba(148,163,184,.34);
    border-radius: 5px;
    min-height: 36px;
}
QScrollBar::handle:vertical:hover {
    background: rgba(94,234,212,.58);
}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical,
QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {
    height: 0;
    background: transparent;
    border: none;
}
QScrollBar:horizontal {
    background: transparent;
    height: 10px;
    margin: 0 8px 3px 8px;
}
QScrollBar::handle:horizontal {
    background: rgba(148,163,184,.34);
    border-radius: 5px;
    min-width: 36px;
}
QScrollBar::handle:horizontal:hover {
    background: rgba(94,234,212,.58);
}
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
