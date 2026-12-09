#!/usr/bin/env python3
"""Build what a release of this repository carries, for Enaga's Apps page: dist/FEMTO8.ENA and the data files
enaga-app.json lists.

    python3 -B tools/release.py [-o dist]

Enaga's own tools/release_app.py does this for apps build_app.py can build; this one builds with build_femto8.py. The
checks of the manifest and the package are Enaga's. .github/workflows/release.yml runs it on a version tag, with the
SDK of the release of Enaga that enaga-app.json names; built with another version of Enaga it says so.
"""
import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import build_femto8 as build  # noqa: E402  (sets ENAGA_BUILD and Enaga's tools path)
import enaga_app  # noqa: E402
import release_app  # noqa: E402


def make(out):
    """out/<folder>.ENA and the data files; returns the package's path."""
    manifest = release_app.check(ROOT)
    app = manifest["apps"][0]
    package = build.build()["package"].read_bytes()
    info = enaga_app.check_package(package)
    out.mkdir(parents=True, exist_ok=True)
    target = out / f"{app['folder']}.ENA"
    target.write_bytes(package)
    print(f"{target}: {info['name']}, {len(package)} bytes, app interface {info['abi']}")
    for entry in app.get("files", []):
        (out / entry["asset"]).write_bytes((ROOT / entry["source"]).read_bytes())
        print(f"{out / entry['asset']}: {entry['path']}")
    if manifest["enaga"] != release_app.sdk_version():
        print("note: enaga-app.json names Enaga %s, this was built with %s" % tuple(
            ".".join(map(str, v)) for v in (manifest["enaga"], release_app.sdk_version())))
    return target


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("-o", "--output", type=Path, default=ROOT / "dist")
    try:
        make(ap.parse_args().output.resolve())
    except enaga_app.Invalid as error:
        print(f"release: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
