# MarcaNotas Desktop

Reconstrução desktop minimalista para abrir e editar arquivos Markdown como alternativa ao Bloco de Notas.

## Objetivo inicial

- App nativo com PySide6/Qt.
- Interface simples, inspirada nos Notas Adesivas do Windows.
- Três modos principais:
  - `Dividido`: editor + visualizador.
  - `Editor`: apenas edição Markdown.
  - `Leitura editável`: tela única estilo visualizador, com edição direta do texto Markdown.

## Ambiente virtual

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -e ".[dev]"
```

## Executar

```powershell
marcanotas
# ou
python -m marcanotas
```

Abrir um arquivo direto:

```powershell
marcanotas caminho\nota.md
```

## Verificar

```powershell
python -m compileall src tests
pytest
```
