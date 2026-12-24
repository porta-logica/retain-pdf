"""Press backend/config/runtime_assets.json The content to be sent to npm Package directory（Fonts, across different platforms Typst），Manually verify each file sha256。

Usage（In the repository root directory）：

    python3 ops/runtime-assets/build_npm_packages.py --out /tmp/retainpdf-npm
    # Then, examine each directory individually npm publish --access public（First, you need to npm Construction completed @retainpdf Organization,npm login）

- "Take the fonts from the warehouse." resources/fonts/；
- Typst From each platform in the list upstream（Typst Official GitHub Publish）Download, extract，Only take the files listed in the list；
- For each file sha256The size must match the list，If there's a discrepancy, stop：The checklist serves as the basis for runtime verification，The package and the list don't match，Users will experience download failures.

The files in the package should be placed in the root directory of the package（npm After packing, in tarball of package/ Down），Backend Download tarball Then, according to the list: path Take it out.
"""

from __future__ import annotations

import argparse
import hashlib
import io
import json
import shutil
import tarfile
import urllib.request
import zipfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
MANIFEST = REPO / "backend" / "config" / "runtime_assets.json"
FONTS_DIR = REPO / "resources" / "fonts"


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _check(path: Path, expected: dict) -> None:
    size = path.stat().st_size
    actual = _sha256(path)
    if actual != expected["sha256"] or size != expected["size"]:
        raise SystemExit(
            f"{path} The list doesn't match the inventory：sha256 {actual}（List {expected['sha256']}），Small and large {size}（List {expected['size']}）"
        )


def _package_json(name: str, version: str, description: str, files: list[dict], license_name: str) -> dict:
    return {
        "name": name,
        "version": version,
        "description": description,
        "license": license_name,
        "homepage": "https://github.com/wxyhgk/retain-pdf",
        "repository": {"type": "git", "url": "git+https://github.com/wxyhgk/retain-pdf.git"},
        "files": [entry["path"] for entry in files],
    }


def build_fonts(spec: dict, out: Path) -> Path:
    target = out / spec["package"].split("/")[-1]
    shutil.rmtree(target, ignore_errors=True)
    target.mkdir(parents=True)
    for entry in spec["files"]:
        source = FONTS_DIR / entry["path"]
        _check(source, entry)
        shutil.copy2(source, target / entry["path"])
    package = _package_json(
        spec["package"],
        spec["package_version"],
        # RetainPDFSerifSC-W*.otf：Variable font, thin cut（Revised version，OFL Preserved Source This name，Therefore, it was renamed），See resources/fonts/README.md
        f"Source Han Serif SC 2.003R (Adobe, unmodified), plus RetainPDF Serif SC (static instances of its variable font, "
        f"renamed as the OFL requires) for RetainPDF's on-demand runtime assets.",
        spec["files"],
        "OFL-1.1",
    )
    (target / "package.json").write_text(json.dumps(package, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return target


def _download(url: str) -> bytes:
    with urllib.request.urlopen(url, timeout=300) as response:  # noqa: S310 - The list was written in stone GitHub Release Address
        return response.read()


def _extract_members(archive: bytes, url: str, wanted: set[str]) -> dict[str, bytes]:
    found: dict[str, bytes] = {}
    if url.endswith(".zip"):
        with zipfile.ZipFile(io.BytesIO(archive)) as bundle:
            for info in bundle.infolist():
                name = Path(info.filename).name
                if name in wanted and not info.is_dir():
                    found[name] = bundle.read(info)
    else:
        with tarfile.open(fileobj=io.BytesIO(archive), mode="r:*") as bundle:
            for member in bundle.getmembers():
                name = Path(member.name).name
                if name in wanted and member.isfile():
                    extracted = bundle.extractfile(member)
                    if extracted is not None:
                        found[name] = extracted.read()
    missing = wanted - set(found)
    if missing:
        raise SystemExit(f"{url} I couldn't find it inside {sorted(missing)}")
    return found


def build_typst(platform: str, spec: dict, version: str, out: Path) -> Path:
    target = out / spec["package"].split("/")[-1]
    shutil.rmtree(target, ignore_errors=True)
    target.mkdir(parents=True)
    archive = _download(spec["upstream"])
    members = _extract_members(archive, spec["upstream"], {entry["path"] for entry in spec["files"]})
    for entry in spec["files"]:
        path = target / entry["path"]
        path.write_bytes(members[entry["path"]])
        if entry.get("executable"):
            path.chmod(0o755)
        _check(path, entry)
    package = _package_json(
        spec["package"],
        spec["package_version"],
        f"Typst {version} CLI ({platform}, official release binary) for RetainPDF's on-demand runtime assets.",
        spec["files"],
        "Apache-2.0",
    )
    (target / "package.json").write_text(json.dumps(package, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return target


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--out", type=Path, required=True, help="Location of the generated package directory（One subdirectory per package）")
    parser.add_argument("--only", choices=["fonts", "typst"], help="Generate only one type")
    args = parser.parse_args()
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    assets = manifest["assets"]
    built: list[Path] = []
    if args.only in (None, "fonts"):
        built.append(build_fonts(assets["fonts"], args.out))
    if args.only in (None, "typst"):
        typst = assets["typst"]
        for platform, spec in typst["platforms"].items():
            built.append(build_typst(platform, spec, typst["version"], args.out))
    print("Package directory（Enter one by one npm publish --access public）：")
    for path in built:
        print(f"  {path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
