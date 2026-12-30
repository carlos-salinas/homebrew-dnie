#!/usr/bin/env python3
"""Generate Homebrew casks from inspected upstream installers on macOS."""
import argparse
import hashlib
import json
from pathlib import Path
import platform
import re
import subprocess
import tempfile
import xml.etree.ElementTree as ET

DNIE_URL = "https://www.dnielectronico.es/descargas/software_MACOS/libpkcs11-dnie-2.0.6.pkg"
ACS_URL = "https://downloads.sourceforge.net/acsccid/acsccid_installer-1.1.13.dmg"
DNIE_MD5 = "901ed3609ba2f166daccbbe627a0f6ba"

def run(*args):
    subprocess.run([str(a) for a in args], check=True)

def digest(path, algorithm="sha256"):
    h = hashlib.new(algorithm)
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()

def download(url, path):
    run("curl", "--fail", "--location", "--proto", "=https",
        "--proto-redir", "=https", "--retry", "2", "--output", path, url)

def inspect_pkg(pkg, expanded):
    print(f"\nInspecting {pkg}", flush=True)
    # Fail closed on signature-check errors; never bypass Gatekeeper.
    run("pkgutil", "--check-signature", pkg)
    run("pkgutil", "--expand", pkg, expanded)
    ids = set()
    for path in expanded.rglob("PackageInfo"):
        identifier = ET.parse(path).getroot().get("identifier")
        if identifier:
            if not re.fullmatch(r"[A-Za-z0-9._-]+", identifier):
                raise ValueError(f"Unexpected package identifier: {identifier}")
            ids.add(identifier)
    if not ids:
        raise RuntimeError("No component receipt identifiers found")
    print("Component receipt identifiers:", ", ".join(sorted(ids)), flush=True)
    return sorted(ids)

def quote(value):
    if "#{" in value or "#@" in value or "#$" in value:
        raise ValueError("Unexpected Ruby interpolation in metadata")
    return json.dumps(value, ensure_ascii=False)

def versioned_url(url, version):
    if url.count(version) != 1:
        raise ValueError(f"Expected version {version!r} exactly once in URL: {url}")
    return json.dumps(url.replace(version, "#{version}"), ensure_ascii=False)

def cask(token, version, url, homepage, name, desc, artifact,
         package_path, receipts, minimum=None, livecheck=None):
    if len(receipts) == 1:
        uninstall = quote(receipts[0])
    else:
        uninstall = "[\n" + "".join("    " + quote(i) + ",\n" for i in receipts) + "  ]"
    # MacOS symbolic versions may vary across Homebrew releases. Current
    # Homebrew supports :tahoe; the DNIe package requires macOS 26+.
    requirement = f"  depends_on macos: :{minimum}\n\n" if minimum else ""
    if isinstance(livecheck, str):
        livecheck_stanza = (
            "  livecheck do\n"
            f"    skip {quote(livecheck)}\n"
            "  end\n\n"
        )
    elif livecheck:
        livecheck_stanza = (
            "  livecheck do\n"
            f"    url {quote(livecheck[0])}\n"
            f"    regex({livecheck[1]})\n"
            "  end\n\n"
        )
    else:
        livecheck_stanza = ""
    return (
        f"cask {quote(token)} do\n"
        f"  version {quote(version)}\n"
        f"  sha256 {quote(digest(artifact))}\n\n"
        f"  url {versioned_url(url, version)}\n"
        f"  name {quote(name)}\n"
        f"  desc {quote(desc)}\n"
        f"  homepage {quote(homepage)}\n\n"
        f"{livecheck_stanza}"
        f"{requirement}"
        f"  pkg {quote(package_path)}\n\n"
        f"  uninstall pkgutil: {uninstall}\n"
        f"end\n"
    )

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=Path(__file__).resolve().parent / "Casks")
    only = parser.add_mutually_exclusive_group()
    only.add_argument("--only-dnie", action="store_true", help="Generate only the DNIe middleware cask")
    only.add_argument("--only-acs", action="store_true", help="Generate only the optional ACS reader driver cask")
    args = parser.parse_args()
    if platform.system() != "Darwin":
        parser.error("Run this on macOS (requires pkgutil and hdiutil)")
    results = {}
    with tempfile.TemporaryDirectory(prefix="dnie-casks-") as temp:
        tmp = Path(temp)
        if not args.only_acs:
            dnie = tmp / "libpkcs11-dnie-2.0.6.pkg"
            download(DNIE_URL, dnie)
            if digest(dnie, "md5") != DNIE_MD5:
                raise RuntimeError("DNIe installer does not match the published MD5; stop and review upstream")
            receipts = inspect_pkg(dnie, tmp / "expanded-dnie")
            results["dnie-middleware"] = cask(
                "dnie-middleware", "2.0.6", DNIE_URL, "https://www.dnielectronico.es/",
                "DNIe Middleware", "Spanish electronic identity card middleware",
                dnie, dnie.name, receipts, "tahoe",
                "The vendor page cannot be checked reliably by Homebrew livecheck")
        if not args.only_dnie:
            dmg = tmp / "acsccid_installer-1.1.13.dmg"
            download(ACS_URL, dmg)
            mount = tmp / "mount"
            mount.mkdir()
            run("hdiutil", "attach", "-readonly", "-nobrowse", "-mountpoint", mount, dmg)
            try:
                packages = sorted(mount.rglob("*.pkg"))
                # The DMG intentionally contains both installer and uninstaller.
                # Select only the exact installer name; don't guess if it changes.
                installers = [p for p in packages if p.name == "acsccid_installer.pkg"]
                if len(installers) != 1:
                    raise RuntimeError(
                        f"Expected exactly one acsccid_installer.pkg, found {len(installers)}: {packages}"
                    )
                pkg = installers[0]
                receipts = inspect_pkg(pkg, tmp / "expanded-acs")
                results["acs-ccid-driver"] = cask(
                    "acs-ccid-driver", "1.1.13", ACS_URL, "https://acsccid.sourceforge.io/",
                    "ACS CCID Driver", "PC/SC driver for ACS smart card readers",
                    dmg, pkg.relative_to(mount).as_posix(), receipts,
                    livecheck=("https://acsccid.sourceforge.io/",
                               r"/acsccid[\s_-]+v?(\d+(?:\.\d+)+)/i"))
            finally:
                run("hdiutil", "detach", mount)
    print("\nReview these candidate casks and signer identities before trusting them:")
    for token, contents in results.items():
        print(f"\n--- {token}.rb ---\n{contents}")
    if input("\nWrite these definitions? [y/N] ").strip().lower() != "y":
        print("No files written.")
        return
    args.output.mkdir(parents=True, exist_ok=True)
    for token, contents in results.items():
        path = args.output / f"{token}.rb"
        # Do not destroy an existing maintained cask.
        with path.open("x", encoding="utf-8") as f:
            f.write(contents)
        print(f"Wrote {path}")

if __name__ == "__main__":
    main()
