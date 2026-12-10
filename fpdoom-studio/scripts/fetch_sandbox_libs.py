#!/usr/bin/env python3
"""Fetch a minimal set of GUI libraries into /tmp/sysroot (no root needed)."""
import gzip
import pathlib
import subprocess
import sys
import urllib.request

ROOT = pathlib.Path("/tmp/sysroot")
INDEX_URLS = [
    "http://archive.ubuntu.com/ubuntu/dists/noble/main/binary-amd64/Packages.gz",
    "http://archive.ubuntu.com/ubuntu/dists/noble-updates/main/binary-amd64/Packages.gz",
]
POOL = "http://archive.ubuntu.com/ubuntu/"
TARGETS = [
    "libglib2.0-0t64", "libfontconfig1", "libfreetype6", "libxkbcommon0",
    "libegl1", "libgl1", "libdbus-1-3", "libicu74", "libpcre2-8-0",
    "libpng16-16t64", "libharfbuzz0b", "libgraphite2-3", "libbrotli1",
    "libbz2-1.0", "libexpat1", "libx11-6", "libxcb1", "libzstd1",
    "libxau6", "libxdmcp6", "libbsd0", "libmd0", "libuuid1", "libglvnd0",
    "libxext6", "libxi6", "libsm6", "libice6", "libxtst6", "libxrender1",
    "libxfixes3", "libxcb-glx0", "libxcb-xfixes0", "libxcb-shm0",
    "libxcb-sync1", "libxcb-xkb1", "libxcb-render0", "libxcb-render-util0",
    "libxcb-icccm4", "libxcb-image0", "libxcb-keysyms1", "libxcb-randr0",
    "libxcb-shape0", "libxcb-util1", "libxkbcommon-x11-0", "libdrm2",
    "libgbm1", "libwayland-client0", "libwayland-server0", "libwayland-egl1",
    "libselinux1", "libmount1", "libblkid1", "libsystemd0", "liblz4-1",
    "libgcrypt20", "libgpg-error0", "libcap2", "libffi8", "libelf1t64",
    "libxkbregistry0", "libevdev2", "libmtdev1",
]


def load_index():
    packages = {}
    for url in INDEX_URLS:
        try:
            raw = urllib.request.urlopen(url, timeout=120).read()
        except Exception as exc:  # noqa: BLE001
            print("index failed", url, exc)
            continue
        text = gzip.decompress(raw).decode("utf-8", "replace")
        for block in text.split("\n\n"):
            info = {}
            for line in block.splitlines():
                if line.startswith(("Package:", "Filename:", "Depends:", "Pre-Depends:")):
                    key, _, value = line.partition(":")
                    info[key] = value.strip()
            if "Package" in info and "Filename" in info:
                packages[info["Package"]] = info
    return packages


def main():
    packages = load_index()
    print("index packages:", len(packages))
    wanted = list(TARGETS)
    seen = set()
    downloaded = []
    ROOT.mkdir(parents=True, exist_ok=True)
    while wanted:
        name = wanted.pop(0)
        if name in seen:
            continue
        seen.add(name)
        info = packages.get(name)
        if not info:
            continue
        for dep in (info.get("Pre-Depends", "") + "," + info.get("Depends", "")).split(","):
            dep = dep.strip().split(" ")[0].split("|")[0].split(":")[0]
            if dep and dep not in seen:
                wanted.append(dep)
        url = POOL + info["Filename"]
        deb = ROOT / pathlib.Path(info["Filename"]).name
        if deb.exists():
            continue
        try:
            urllib.request.urlretrieve(url, deb)
            downloaded.append(deb)
        except Exception as exc:  # noqa: BLE001
            print("download failed", name, exc)
    print("downloaded", len(downloaded), "debs")
    for deb in sorted(ROOT.glob("*.deb")):
        subprocess.run(["dpkg-deb", "-x", str(deb), str(ROOT)], check=False)
    print("extracted to", ROOT)


if __name__ == "__main__":
    sys.exit(main())
