from __future__ import annotations

import argparse
import platform
import shutil
import subprocess
import sys
from pathlib import Path


APP_NAME = "MarcaNotas"
SUPPORTED_TARGETS = {"windows", "linux"}


def main() -> int:
    parser = argparse.ArgumentParser(description="Build MarcaNotas desktop binaries.")
    parser.add_argument("target", choices=sorted(SUPPORTED_TARGETS))
    parser.add_argument("--onefile", action="store_true", help="Build a single executable instead of faster onedir output.")
    args = parser.parse_args()

    root = Path(__file__).resolve().parents[1]
    target = args.target
    current = current_target()

    print(f"[1/6] Validando ambiente para build {target}...", flush=True)
    if current != target:
        print(
            f"Erro: PyInstaller nao faz cross-build confiavel. "
            f"Rode build/{script_name(target)} em {target}. SO atual: {current}.",
            flush=True,
        )
        return 2

    icon = root / "assets" / "icon.ico"
    if not icon.exists():
        print(f"Erro: icone nao encontrado em {icon}", flush=True)
        return 2
    fonts_dir = root / "assets" / "fonts"
    if not any(fonts_dir.glob("*.ttf")):
        print(f"Erro: fontes Roboto nao encontradas em {fonts_dir}", flush=True)
        return 2

    if not pyinstaller_available():
        print('Erro: PyInstaller nao instalado. Rode: python -m pip install -e ".[build]"', flush=True)
        return 2

    dist_root = root / "dist" / target
    work_root = root / ".build" / "pyinstaller" / target
    spec_root = root / ".build" / "spec" / target
    entrypoint = root / "src" / "marcanotas" / "__main__.py"

    print("[2/6] Limpando artefatos anteriores...", flush=True)
    shutil.rmtree(dist_root, ignore_errors=True)
    shutil.rmtree(work_root, ignore_errors=True)
    shutil.rmtree(spec_root, ignore_errors=True)
    dist_root.mkdir(parents=True, exist_ok=True)
    work_root.mkdir(parents=True, exist_ok=True)
    spec_root.mkdir(parents=True, exist_ok=True)

    print("[3/6] Preparando comando PyInstaller...", flush=True)
    cmd = [
        sys.executable,
        "-m",
        "PyInstaller",
        "--noconfirm",
        "--clean",
        "--windowed",
        "--name",
        APP_NAME,
        "--distpath",
        str(dist_root),
        "--workpath",
        str(work_root),
        "--specpath",
        str(spec_root),
        "--paths",
        str(root / "src"),
        "--icon",
        str(icon),
        "--add-data",
        f"{icon}{data_separator()}assets",
        "--add-data",
        f"{fonts_dir}{data_separator()}assets/fonts",
        "--collect-all",
        "pygments",
        "--hidden-import",
        "markdown_it",
    ]
    cmd.append("--onefile" if args.onefile else "--onedir")
    cmd.append(str(entrypoint))

    print("[4/6] Construindo executavel. Isso pode demorar...", flush=True)
    subprocess.run(cmd, cwd=root, check=True)

    print("[5/6] Copiando recursos da build...", flush=True)
    output_dir = output_path(dist_root, target, args.onefile)
    if not args.onefile:
        output_dir = flatten_onedir(dist_root)

    print("[6/6] Build concluida.", flush=True)
    print(f"Saida: {output_dir}", flush=True)
    return 0


def current_target() -> str:
    system = platform.system().lower()
    if system.startswith("win"):
        return "windows"
    if system == "linux":
        return "linux"
    return system


def script_name(target: str) -> str:
    return "windows.ps1" if target == "windows" else "linux.sh"


def pyinstaller_available() -> bool:
    try:
        subprocess.run(
            [sys.executable, "-m", "PyInstaller", "--version"],
            check=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
    except (OSError, subprocess.CalledProcessError):
        return False
    return True


def data_separator() -> str:
    return ";" if current_target() == "windows" else ":"


def flatten_onedir(dist_root: Path) -> Path:
    app_dir = dist_root / APP_NAME
    if not app_dir.is_dir():
        return dist_root
    for item in app_dir.iterdir():
        target = dist_root / item.name
        if target.exists():
            if target.is_dir():
                shutil.rmtree(target)
            else:
                target.unlink()
        shutil.move(str(item), str(target))
    app_dir.rmdir()
    return dist_root


def output_path(dist_root: Path, target: str, onefile: bool) -> Path:
    suffix = ".exe" if target == "windows" else ""
    if onefile:
        return dist_root / f"{APP_NAME}{suffix}"
    return dist_root / APP_NAME


if __name__ == "__main__":
    raise SystemExit(main())
