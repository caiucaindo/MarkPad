# AGENTS.md

## Projeto Atual
- App ativo: desktop Python/PySide6 em `src/markpad/`.
- Arquivos web raiz (`index.html`, `styles.css`, `app.js`) são legado/protótipo; não use como base para novas features desktop.
- Entry point CLI: `markpad` via `pyproject.toml`, chamando `markpad.__main__:main`.

## Setup
- Python requerido: `>=3.12`.
- Criar/usar venv local antes de instalar deps:
  `python -m venv .venv`
  `.\.venv\Scripts\Activate.ps1`
  `python -m pip install --upgrade pip`
  `python -m pip install -e ".[dev]"`

## Comandos
- Rodar app: `python -m markpad` ou `markpad` após install editable.
- Abrir arquivo direto: `markpad caminho\nota.md`.
- Verificação rápida: `.venv\Scripts\python.exe -m compileall src tests`.
- Testes: `.venv\Scripts\python.exe -m pytest`.
- Teste único: `.venv\Scripts\python.exe -m pytest tests/test_app_paths.py::test_txt_files_are_saved_as_markdown`.
- Build Windows: `.\build\windows.ps1` gera `dist/windows/MarkPad.exe` e `_internal/`.
- Build Linux: `bash build/linux.sh` gera `dist/linux/MarkPad` e `_internal/`; rode no Linux, PyInstaller não faz cross-build confiável.

## Arquitetura
- `src/markpad/app.py`: janela Qt, toolbars, modos, abrir/salvar arquivos, edição Markdown.
- `src/markpad/renderer.py`: Markdown -> HTML via `markdown-it-py` + code highlight via `pygments`.
- `src/markpad/view_modes.py`: ciclo dos três modos (`SPLIT`, `EDITOR`, `FOCUS`).
- Testes unitários ficam em `tests/`; `pyproject.toml` já define `pythonpath = ["src"]`.

## Comportamentos Importantes
- App aceita abrir `.md`, `.markdown` e `.txt`.
- Salvamento sempre deve terminar em Markdown: `.txt` ou arquivo sem extensão vira `.md` via `save_path_for_markdown`.
- `Ctrl+S` em arquivo não-Markdown deve confirmar antes de criar `.md`; depois `current_file` passa a ser `.md`.
- Modos de tela alternam por `Ctrl+Tab`: dividido, editor, leitura editável.
- Modo leitura editável usa `QTextEdit` rich text sincronizado para Markdown; editor/dividido usam `MarkdownEditor` textual.
- Renderer deve manter `html=False`; não habilitar HTML cru no Markdown sem necessidade explícita.

## Cuidados
- Para validar UI sem abrir janela real, use `QT_QPA_PLATFORM=offscreen` em comando isolado.
- Não commitar `.venv/`, `__pycache__/`, `.pytest_cache/`, `dist/`, `build/` ou `*.egg-info/`.
