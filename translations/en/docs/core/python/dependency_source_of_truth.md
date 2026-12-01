> English translation of [docs/core/python/dependency_source_of_truth.md](../../../../../docs/core/python/dependency_source_of_truth.md). The Chinese original is authoritative.

# Python Dependencies: A Single Source of Truth

The Python backend maintains dependencies using a deployable unit approach:

- Pipeline: [`backend/pipeline/pyproject.toml`](../../../../../backend/pipeline/pyproject.toml)
- The backend workspace [`backend/pyproject.toml`](../../../../../backend/pyproject.toml) only includes `uv` workspace members, eliminating redundant declarations of third-party dependencies.

## Current Maintenance Practices

- Runtime dependencies for each service: defined in the `project.dependencies` section of the corresponding member's `pyproject.toml` file.
- Test dependencies for each service: defined in the `project.optional-dependencies.test` section of the corresponding member's `pyproject.toml` file.
- Dependencies for optional features: defined in the "extra" section of the member's `pyproject.toml` file. Currently, only the pipeline has the `scan-ocr` feature (using `rapidocr` and `onnxruntime` for OCR and formula recognition in scanned documents, last updated 2026-11-26).
  The backend workspace depends on `retainpdf-pipeline[scan-ocr]`. This dependency is included in development environments, CI pipelines, and Docker images (using `uv export`). The generated Docker manifest includes this dependency, while the desktop manifest only includes essential dependencies (this step is skipped if the required packages are not installed).
- Python version: specified in `project.requires-python`.
- Non-Python binary dependencies: specified in `tool.retain_pdf.external-binaries`.

**Do not directly modify the following generated files:**

- `ops/deployment/docker/requirements-app.txt`
- `ops/deployment/docker/requirements-test.txt`
- `frontend/desktop/requirements-desktop-*.txt`

## Update Process

After modifying a member's `pyproject.toml` file, run the following command:

```bash
python backend/pipeline/devtools/sync_python_requirements.py --repo-root .
```

To only check for discrepancies:

```bash
python backend/pipeline/devtools/sync_python_requirements.py --repo-root . --check
```

## Python Packages from This Repository in Desktop Installer Packages

Starting 2026-11-22, the `ops/release/desktop_python_bundle.py` script is used to install Python packages from this repository in desktop installer packages for all three platforms:

- Packages included: Determined by the `[tool.uv.workspace].members` section in `backend/pyproject.toml`. Adding a new package to the workspace will automatically include it in the installer package, without requiring changes to the packaging script. Previously, each platform had its own list, but after the backend split out the translation engine packages (`retainpdf-translation-classic` and `retainpdf-translation-agent`) that only load translation engine packages as strings, the lists were not updated. This caused `ModuleNotFoundError` errors for the v2026.11.22 translation on all three platforms.
- Verification: After installation (using `ops/release/desktop_python_check.py`), the following checks are performed using the Python interpreter included in the installer package:
  - All workspace packages and their declared dependencies are installed.
  - Each module can be imported.
  - All entry points registered in the translation engine registry can be loaded.
  - All third-party libraries referenced in the source code (including those used in functions) are installed.
  - Any optional third-party libraries are listed in the `OPTIONAL_IMPORTS` section with a clear explanation of their purpose.
- Continuous Integration: The `.github/workflows/desktop-python-bundle.yml` workflow runs the same installation process on Linux and Windows whenever changes are made to the backend Python packages or desktop dependency manifests. This allows for early detection of issues before releases.

To verify locally:

```bash
python -m venv /tmp/bundle-venv && /tmp/bundle-venv/bin/python -m pip install -r frontend/desktop/requirements-desktop-posix.txt
python ops/release/desktop_python_bundle.py install --pip-python /tmp/bundle-venv/bin/python
python ops/release/desktop_python_bundle.py check --python /tmp/bundle-venv/bin/python
```

### Python Interpreter and glibc Baseline in Linux Installer Packages (2026-11-23)

Previously, the Linux `.deb` package included the entire Python interpreter from the `actions/setup-python` tool cache. This caused three issues (issue #162):
1. The `RUNPATH` was hardcoded to `/opt/hostedtoolcache/...`, which could conflict with the system's Python installation.
2. It was compiled on `ubuntu-latest` (version 26.04), requiring GLIBC_2.38 and `termios` version 2.42, which are not available on Ubuntu 22.04 or Debian 12.
3. It required system libraries like `libssl.so.3`, `libffi.so.8`, and `libsqlite3.so.0`, which were not declared in the `.deb` package.

Now (in the Linux job of `.github/workflows/build-desktop-packages.yml`):

- The Python interpreter is now using the standalone build from [python-build-standalone](https://github.com/astral-sh/python-build-standalone), specifically `cpython-3.11.x-x86_64-unknown-linux-gnu-install_only_stripped`.  The URL and SHA256 checksum are fixed at the top of the workflow (`LINUX_PYTHON_STANDALONE_URL` / `LINUX_PYTHON_STANDALONE_SHA256`) and are verified using `sha256sum -c`. This interpreter includes a statically linked `libpython`, as well as OpenSSL, SQLite, libffi, xz, bzip2, zlib, and uuid. The `RUNPATH` is only `$ORIGIN`, requiring only GLIBC_2.17. To change versions, copy the checksum from the `SHA256SUMS` file of the corresponding release, and maintain the minor version consistency with other platforms (currently 3.11).
- After extraction, Tcl/Tk and `_tkinter` (which have a `RUNPATH` of `/tools/deps/lib` on the build machine), `_crypt` (the only module that requires the system's `libcrypt.so.1`), and `lib/libpython3.*.so*` (which are only for embedded use) are removed.  Only manylinux wheels are installed (`--only-binary=:all:`).
- Rust (`rust_api`, `retain-jobsd`, and `retainpdf`) are compiled using `cargo zigbuild --target x86_64-unknown-linux-gnu.2.28`, ensuring compatibility with glibc 2.28.  The build machine's operating system does not affect this. The commands used to preheat the workflow are identical. Typst uses a statically linked musl version and does not require glibc.
- After the package is built, the `.deb` file is extracted, and the `ops/release/check_linux_glibc_baseline.py` script is run:
  - This script verifies that the glibc version required by each ELF file does not exceed `LINUX_GLIBC_BASELINE` (2.28, required by Debian 10 / RHEL 8 / Ubuntu 20.04; Electron 44 also requires 2.25).
  - It also ensures that the ELF files included with Python only depend on glibc's own libraries, `libgcc_s`, `libstdc++`, `libz` (allowed by manylinux), and files included in the package.
  - If wheels are upgraded to newer versions or someone changes the build process to compile on the build machine, this script will detect those changes and fail the build.
- `relocate_linux_python_runpath.py` is kept as a fallback:  `relocate` removes any non-`$ORIGIN` entries from the `RUNPATH`, and `check` clears the `LD_LIBRARY_PATH` and runs the Python interpreter from the package to import `ssl`, `sqlite3`, and `ctypes`.

## Current Dependencies

Runtime Python packages:

- `Pillow`
- `PyMuPDF`
- `pikepdf`
- `requests`
- `urllib3`

Test dependencies:

- `pytest`
- `python-docx` (for Word export testing)

Non-Python binary dependencies:

- `typst`: Required.
- `gs`: Optional, required for PDF compression.

## Rationale

Previously, Docker, the desktop application, and the CI pipeline each maintained their own `requirements` files, which led to problems:

- Packages could be missing on certain platforms.
- Runtime and desktop packaging versions could drift.
- CI builds could pass, but local or release builds could fail.

The current approach aims to:

- Centralize dependency management in a single location.
- Generate dependencies in multiple places.
- Use the `--check` flag in CI to prevent dependency drift from being introduced into the main branch.