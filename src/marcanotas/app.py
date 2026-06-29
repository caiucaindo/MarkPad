from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtGui import QAction, QFont, QKeySequence
from PySide6.QtWidgets import (
    QApplication,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QSplitter,
    QTextBrowser,
    QTextEdit,
    QToolBar,
    QVBoxLayout,
    QWidget,
)

from marcanotas.renderer import render_markdown
from marcanotas.view_modes import ViewMode, next_mode


class MainWindow(QMainWindow):
    def __init__(self, file_path: str | None = None) -> None:
        super().__init__()
        self.current_file: Path | None = Path(file_path) if file_path else None
        self.mode = ViewMode.SPLIT
        self.setWindowTitle("MarcaNotas")
        self.resize(980, 680)
        self.setStyleSheet(STYLE)

        self.editor = QTextEdit()
        self.editor.setAcceptRichText(False)
        self.editor.setFont(QFont("Cascadia Mono", 11))
        self.editor.textChanged.connect(self.refresh_preview)

        self.preview = QTextBrowser()
        self.preview.setOpenExternalLinks(True)

        self.focus_editor = QTextEdit()
        self.focus_editor.setAcceptRichText(False)
        self.focus_editor.setFont(QFont("Segoe UI", 12))
        self.focus_editor.textChanged.connect(self.sync_focus_to_editor)

        self.splitter = QSplitter(Qt.Orientation.Horizontal)
        self.splitter.addWidget(self.editor)
        self.splitter.addWidget(self.preview)
        self.splitter.setSizes([480, 500])

        self.mode_label = QLabel("Dividido")
        self.mode_button = QPushButton("Alternar modo")
        self.mode_button.clicked.connect(self.cycle_mode)

        shell = QWidget()
        layout = QVBoxLayout(shell)
        layout.setContentsMargins(10, 10, 10, 10)
        layout.setSpacing(8)
        header = QHBoxLayout()
        header.addWidget(QLabel("MarcaNotas"))
        header.addStretch()
        header.addWidget(self.mode_label)
        header.addWidget(self.mode_button)
        layout.addLayout(header)
        layout.addWidget(self.splitter)
        layout.addWidget(self.focus_editor)
        self.setCentralWidget(shell)

        self.create_actions()
        self.load_initial_text()
        self.apply_mode()

    def create_actions(self) -> None:
        toolbar = QToolBar("Arquivo")
        toolbar.setMovable(False)
        self.addToolBar(toolbar)

        open_action = QAction("Abrir", self)
        open_action.setShortcut(QKeySequence.StandardKey.Open)
        open_action.triggered.connect(self.open_file)
        toolbar.addAction(open_action)

        save_action = QAction("Salvar", self)
        save_action.setShortcut(QKeySequence.StandardKey.Save)
        save_action.triggered.connect(self.save_file)
        toolbar.addAction(save_action)

        mode_action = QAction("Modo", self)
        mode_action.setShortcut("Ctrl+Tab")
        mode_action.triggered.connect(self.cycle_mode)
        toolbar.addAction(mode_action)

    def load_initial_text(self) -> None:
        if self.current_file and self.current_file.exists():
            self.editor.setPlainText(self.current_file.read_text(encoding="utf-8"))
        else:
            self.editor.setPlainText("# Nova nota\n\nEscreva seu Markdown aqui.")
        self.refresh_preview()

    def refresh_preview(self) -> None:
        self.preview.setHtml(render_markdown(self.editor.toPlainText()))
        if self.focus_editor.toPlainText() != self.editor.toPlainText():
            self.focus_editor.blockSignals(True)
            self.focus_editor.setPlainText(self.editor.toPlainText())
            self.focus_editor.blockSignals(False)

    def sync_focus_to_editor(self) -> None:
        if self.editor.toPlainText() == self.focus_editor.toPlainText():
            return
        self.editor.blockSignals(True)
        self.editor.setPlainText(self.focus_editor.toPlainText())
        self.editor.blockSignals(False)
        self.preview.setHtml(render_markdown(self.focus_editor.toPlainText()))

    def cycle_mode(self) -> None:
        self.mode = next_mode(self.mode)
        self.apply_mode()

    def apply_mode(self) -> None:
        self.splitter.setVisible(self.mode != ViewMode.FOCUS)
        self.editor.setVisible(self.mode == ViewMode.SPLIT or self.mode == ViewMode.EDITOR)
        self.preview.setVisible(self.mode == ViewMode.SPLIT)
        self.focus_editor.setVisible(self.mode == ViewMode.FOCUS)
        labels = {ViewMode.SPLIT: "Dividido", ViewMode.EDITOR: "Editor", ViewMode.FOCUS: "Leitura editável"}
        self.mode_label.setText(labels[self.mode])

    def open_file(self) -> None:
        name, _ = QFileDialog.getOpenFileName(self, "Abrir Markdown", "", "Markdown (*.md *.markdown);;Texto (*.txt);;Todos (*.*)")
        if not name:
            return
        self.current_file = Path(name)
        self.editor.setPlainText(self.current_file.read_text(encoding="utf-8"))
        self.setWindowTitle(f"MarcaNotas — {self.current_file.name}")

    def save_file(self) -> None:
        if self.current_file is None:
            name, _ = QFileDialog.getSaveFileName(self, "Salvar Markdown", "nota.md", "Markdown (*.md);;Texto (*.txt)")
            if not name:
                return
            self.current_file = Path(name)
        self.current_file.write_text(self.editor.toPlainText(), encoding="utf-8")
        self.setWindowTitle(f"MarcaNotas — {self.current_file.name}")
        QMessageBox.information(self, "MarcaNotas", "Nota salva.")


STYLE = """
QMainWindow, QWidget { background: #fff2a8; color: #222; font-family: 'Segoe UI'; }
QToolBar { background: #ffe66d; border: 0; spacing: 6px; padding: 5px; }
QPushButton, QToolButton { background: rgba(255,255,255,.55); border: 1px solid rgba(0,0,0,.12); border-radius: 8px; padding: 6px 10px; }
QTextEdit, QTextBrowser { background: #fff7bf; border: 1px solid rgba(0,0,0,.14); border-radius: 12px; padding: 10px; }
QSplitter::handle { background: rgba(0,0,0,.12); width: 2px; }
"""


def run(argv: list[str]) -> int:
    app = QApplication(argv)
    file_path = argv[1] if len(argv) > 1 else None
    window = MainWindow(file_path)
    window.show()
    return app.exec()
