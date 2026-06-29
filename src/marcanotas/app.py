from __future__ import annotations

import re
from pathlib import Path

from PySide6.QtCore import QTimer, Qt
from PySide6.QtGui import QAction, QFont, QKeySequence, QTextBlockFormat, QTextCharFormat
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


def save_path_for_markdown(path: Path) -> Path:
    """Garante que textos abertos como .txt sejam salvos como Markdown."""
    if path.suffix.lower() not in MARKDOWN_SUFFIXES:
        return path.with_suffix(".md")
    return path


def needs_markdown_save_confirmation(path: Path | None) -> bool:
    return path is not None and path.suffix.lower() not in MARKDOWN_SUFFIXES


class MarkdownEditor(QTextEdit):
    """Editor textual com continuação automática de listas/citações."""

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

        self.preview = QTextBrowser()
        self.preview.setObjectName("markdownPreview")
        self.preview.setOpenExternalLinks(True)

        self.focus_editor = QTextEdit()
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
        self.mode_label = QLabel()
        self.mode_label.setObjectName("modeLabel")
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
        meta_stack.addWidget(self.mode_label, alignment=Qt.AlignmentFlag.AlignRight)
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

        open_action = QAction("Abrir", self)
        open_action.setShortcut(QKeySequence.StandardKey.Open)
        open_action.setToolTip("Abrir nota Markdown ou texto (Ctrl+O)")
        open_action.triggered.connect(self.open_file)
        toolbar.addAction(open_action)

        self.save_action = QAction("Salvar", self)
        self.save_action.setShortcut(QKeySequence.StandardKey.Save)
        self.save_action.setToolTip("Salvar nota atual (Ctrl+S)")
        self.save_action.triggered.connect(self.save_file)

        save_as_action = QAction("Salvar como", self)
        save_as_action.setShortcut(QKeySequence("Ctrl+Shift+S"))
        save_as_action.triggered.connect(self.save_file_as)
        self.addAction(save_as_action)

        save_menu = QMenu(self)
        save_menu.addAction(save_as_action)

        save_button = HoverMenuButton()
        save_button.setText("Salvar")
        save_button.setDefaultAction(self.save_action)
        save_button.setMenu(save_menu)
        save_button.setPopupMode(QToolButton.ToolButtonPopupMode.MenuButtonPopup)
        save_button.setToolTip("Salvar. Passe o mouse para Salvar como (Ctrl+Shift+S).")
        toolbar.addWidget(save_button)
        toolbar.addSeparator()

        mode_action = QAction("Modo", self)
        mode_action.setShortcut("Ctrl+Tab")
        mode_action.setToolTip("Alternar modo (Ctrl+Tab)")
        mode_action.triggered.connect(self.cycle_mode)
        toolbar.addAction(mode_action)

        return toolbar

    def create_markdown_toolbar(self) -> QToolBar:
        toolbar = QToolBar("Markdown")
        toolbar.setObjectName("markdownToolbar")
        toolbar.setMovable(False)
        toolbar.setFloatable(False)

        self.heading_box = QComboBox()
        self.heading_box.setObjectName("headingBox")
        self.heading_box.addItems(["Texto", "H1", "H2", "H3", "H4", "H5", "H6", "H7"])
        self.heading_box.setToolTip("Aplicar nível de título")
        self.heading_box.activated.connect(self.apply_heading)
        toolbar.addWidget(self.heading_box)
        toolbar.addSeparator()

        self.bold_action = QAction("Negrito", self)
        self.bold_action.setShortcut(QKeySequence.StandardKey.Bold)
        self.bold_action.setCheckable(True)
        self.bold_action.triggered.connect(lambda checked=False: self.toggle_inline("**", self.bold_action))
        toolbar.addAction(self.bold_action)

        self.italic_action = QAction("Itálico", self)
        self.italic_action.setShortcut(QKeySequence.StandardKey.Italic)
        self.italic_action.setCheckable(True)
        self.italic_action.triggered.connect(lambda checked=False: self.toggle_inline("*", self.italic_action))
        toolbar.addAction(self.italic_action)

        self.code_action = QAction("Código", self)
        self.code_action.setCheckable(True)
        self.code_action.triggered.connect(lambda checked=False: self.toggle_inline("`", self.code_action))
        toolbar.addAction(self.code_action)

        quote = QAction("Citação", self)
        quote.triggered.connect(lambda checked=False: self.toggle_line_prefix("> "))
        toolbar.addAction(quote)

        bullet = QAction("Lista", self)
        bullet.triggered.connect(lambda checked=False: self.toggle_line_prefix("- "))
        toolbar.addAction(bullet)

        code_block = QAction("Bloco código", self)
        code_block.triggered.connect(self.toggle_code_block)
        toolbar.addAction(code_block)

        return toolbar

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
        self.mode_label.setText(f"Modo: {labels[self.mode]}")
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
        text = re.sub(r"^#{1,7}\s+", "", cursor.selectedText())
        cursor.insertText(text if index == 0 else f"{'#' * index} {text}")
        self.editor.setFocus()

    def apply_rich_heading(self, index: int) -> None:
        cursor = self.focus_editor.textCursor()
        block = QTextBlockFormat()
        block.setHeadingLevel(min(index, 6))
        cursor.mergeBlockFormat(block)
        char_format = QTextCharFormat()
        sizes = {0: 12, 1: 24, 2: 21, 3: 18, 4: 16, 5: 14, 6: 13, 7: 12}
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
    background: #eef3f8;
    color: #172033;
    font-family: 'Segoe UI';
}
QWidget#appHeader {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #0f172a, stop:.55 #164e63, stop:1 #0d9488);
    border: 1px solid rgba(255,255,255,.18);
    border-radius: 22px;
}
QLabel#titleLabel {
    color: #ffffff;
    font-size: 25px;
    font-weight: 800;
    letter-spacing: -0.04em;
}
QLabel#subtitleLabel {
    color: rgba(255,255,255,.78);
    font-size: 13px;
}
QLabel#modeLabel {
    color: #ecfeff;
    background: rgba(255,255,255,.14);
    border: 1px solid rgba(255,255,255,.22);
    border-radius: 13px;
    padding: 6px 12px;
    font-size: 13px;
    font-weight: 700;
}
QLabel#pathLabel {
    color: rgba(255,255,255,.72);
    font-size: 12px;
}
QToolBar {
    background: rgba(255,255,255,.78);
    border: 1px solid #dbe4ef;
    border-radius: 16px;
    spacing: 7px;
    padding: 8px;
}
QToolBar::separator {
    background: #d7e1ec;
    width: 1px;
    margin: 5px 7px;
}
QToolButton {
    background: #ffffff;
    color: #1e293b;
    border: 1px solid #d6e0eb;
    border-radius: 11px;
    padding: 7px 11px;
    font-weight: 600;
}
QToolButton:hover {
    background: #f0fdfa;
    border-color: #5eead4;
    color: #0f766e;
}
QToolButton:pressed {
    background: #ccfbf1;
}
QToolButton:checked {
    background: #0f766e;
    border-color: #0f766e;
    color: #ffffff;
}
QToolButton::menu-indicator {
    image: none;
    width: 0;
}
QComboBox {
    background: #ffffff;
    color: #172033;
    border: 1px solid #d6e0eb;
    border-radius: 11px;
    padding: 7px 30px 7px 11px;
    font-weight: 700;
    min-width: 92px;
}
QComboBox:hover {
    border-color: #38bdf8;
}
QComboBox::drop-down {
    border: 0;
    width: 24px;
}
QComboBox QAbstractItemView {
    background: #ffffff;
    border: 1px solid #d6e0eb;
    border-radius: 10px;
    selection-background-color: #ccfbf1;
    selection-color: #0f766e;
    padding: 5px;
}
QTextEdit, QTextBrowser {
    background: #f8fafc;
    color: #172033;
    border: 1px solid #d7e1ec;
    border-radius: 20px;
    padding: 16px;
}
QTextEdit:focus {
    border: 1px solid #14b8a6;
    background: #ffffff;
}
QTextEdit {
    selection-background-color: #99f6e4;
    selection-color: #0f172a;
}
QTextBrowser#markdownPreview {
    background: #ffffff;
}
QSplitter::handle {
    background: #cbd7e5;
    width: 6px;
    margin: 20px 4px;
    border-radius: 3px;
}
QMenu {
    background: #ffffff;
    border: 1px solid #d6e0eb;
    border-radius: 12px;
    padding: 6px;
}
QMenu::item {
    padding: 7px 18px;
    border-radius: 8px;
}
QMenu::item:selected {
    background: #ccfbf1;
    color: #0f766e;
}
"""


def run(argv: list[str]) -> int:
    app = QApplication(argv)
    file_path = argv[1] if len(argv) > 1 else None
    window = MainWindow(file_path)
    window.show()
    return app.exec()
