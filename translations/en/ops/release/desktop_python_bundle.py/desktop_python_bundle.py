"""The repository within the installation package Python Package：These three platforms share this document（.github/workflows/build-desktop-packages.yml Adjust it）。

Previously, each of the three platforms had its own document detailing "Which packages to install."：The backend has split the translation engine into retainpdf-translation-classic / -agent Later
（They only load based on strings，Not a dependency of any package），None of the three lists were updated，v2026.11.22 The translations on the three platforms all reported
ModuleNotFoundError。 Now：

- Which packages should be installed in the backend workspace?（backend/pyproject.toml of [tool.uv.workspace].members），Automatically follow the backend package；
- First, install wheel / setuptools（Missing wheel Time --no-build-isolation Report invalid command 'bdist_wheel'）；
- After installation, use the installation package's built-in Python Running desktop_python_check.py：The workspace package and its dependencies must be present in each module import、
  The translation engine entry can load, source code import I have installed all the third-party libraries. If any step fails, the exit code is non- 0，The construction project failed.

Usage：
  python ops/release/desktop_python_bundle.py members
  python ops/release/desktop_python_bundle.py install --pip-python <Packing bags python> [--target <site-packages>]
  python ops/release/desktop_python_bundle.py check --python <The installation package includes: python> [--pythonpath <site-packages>]
"""
from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
import tomllib
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
CHECK_SCRIPT = Path(__file__).with_name("desktop_python_check.py")


def services_root() -> Path:
    return Path(os.environ.get("RETAIN_PDF_SERVICES_ROOT") or REPO_ROOT / "backend").resolve()


def workspace_members(root: Path | None = None) -> list[tuple[str, Path]]:
    """Backend Workspace Members：[(Package name, Table of Contents)]，Please follow the order as listed in the work area."""
    root = root or services_root()
    workspace = tomllib.loads((root / "pyproject.toml").read_text(encoding="utf-8"))
    members = workspace["tool"]["uv"]["workspace"]["members"]
    result = []
    for member in members:
        directory = (root / member).resolve()
        project = tomllib.loads((directory / "pyproject.toml").read_text(encoding="utf-8"))["project"]
        result.append((project["name"], directory))
    return result


def run(command: list[str], **kwargs) -> None:
    print("+ " + " ".join(str(part) for part in command), flush=True)
    result = subprocess.run(command, **kwargs)
    if result.returncode != 0:
        raise SystemExit(f"Failure（exit={result.returncode}）：{' '.join(str(part) for part in command)}")


def install(pip_python: str, target: str = "") -> None:
    run([pip_python, "-m", "pip", "install", "--upgrade", "wheel", "setuptools"])
    for name, directory in workspace_members():
        command = [pip_python, "-m", "pip", "install", "--no-deps", "--no-build-isolation"]
        if target:
            command += ["--target", target, "--upgrade"]
        run([*command, str(directory)])
        print(f"installed {name}", flush=True)


def check(python: str, pythonpath: str = "") -> None:
    # Now, the working directory has been changed，Relative path（As .bundle-venv/bin/python）First, convert it to an absolute path；List of commands only PATH Find.
    python = os.path.abspath(python) if Path(python).exists() else (shutil.which(python) or python)
    env = dict(os.environ, PYTHONIOENCODING="utf-8", PYTHONUTF8="1")
    if pythonpath:
        env["PYTHONPATH"] = pythonpath
    names = ",".join(name for name, _ in workspace_members())
    # Run it in the temporary directory：Prevent the source code directory in the repository from being mixed in sys.path，The only one that can be checked is the one that has been put in.
    run([python, str(CHECK_SCRIPT), "--members", names], env=env, cwd=str(Path(CHECK_SCRIPT).anchor))


def main(argv: list[str] | None = None) -> int:
    # Windows The control console for the machine is cp1252，Printing in Chinese will UnicodeEncodeError（2026-11-22 Desktop Python Bundle The first time I ran, I got a red card）。
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("members")
    install_parser = sub.add_parser("install")
    install_parser.add_argument("--pip-python", default=sys.executable)
    install_parser.add_argument("--target", default="")
    check_parser = sub.add_parser("check")
    check_parser.add_argument("--python", required=True)
    check_parser.add_argument("--pythonpath", default="")
    args = parser.parse_args(argv)
    if args.command == "members":
        for name, directory in workspace_members():
            print(f"{name}\t{directory}")
    elif args.command == "install":
        install(args.pip_python, args.target)
    else:
        check(args.python, args.pythonpath)
    return 0


if __name__ == "__main__":
    sys.exit(main())
