"""无 root  provision Chromium 运行库：从 Debian bookworm 镜像解析依赖闭包，
下载 .deb 并解包到 /tmp/pwlibs，供 LD_LIBRARY_PATH 使用。

只用于本沙箱里跑 Playwright 浏览器走查；不碰 /workspace 下的产品代码。
"""
from __future__ import annotations

import gzip
import io
import os
import re
import subprocess
import sys
import urllib.request
from pathlib import Path

MIRROR = "http://deb.debian.org/debian"
WORK = Path("/tmp/pwdeb")
LIBS = Path("/tmp/pwlibs")
WORK.mkdir(parents=True, exist_ok=True)
LIBS.mkdir(parents=True, exist_ok=True)

SEED = [
    "libatomic1", "libx11-6", "libxcomposite1", "libxdamage1", "libxext6",
    "libxfixes3", "libxrandr2", "libasound2", "libatk1.0-0",
    "libatk-bridge2.0-0", "libatspi2.0-0", "libdbus-1-3", "libgbm1",
    "libglib2.0-0", "libnspr4", "libnss3", "libxcb1", "libxkbcommon0",
    # 文字渲染：fontconfig 库 + 配置 + 拉丁与中文字体（否则 Skia FATAL）
    "libfontconfig1", "libfreetype6", "fontconfig-config",
    "fonts-dejavu-core", "fonts-wqy-zenhei",
]


def fetch_index() -> dict[str, dict]:
    url = f"{MIRROR}/dists/bookworm/main/binary-amd64/Packages.gz"
    print("fetching", url)
    raw = urllib.request.urlopen(url, timeout=120).read()
    text = gzip.decompress(raw).decode("utf-8", "replace")
    pkgs: dict[str, dict] = {}
    for stanza in text.split("\n\n"):
        if not stanza.strip():
            continue
        meta: dict[str, str] = {}
        for line in stanza.splitlines():
            if line[0] in " \t":
                continue
            if ":" in line:
                k, v = line.split(":", 1)
                meta[k.strip()] = v.strip()
        name = meta.get("Package")
        if name:
            pkgs[name] = meta
    print(f"index packages: {len(pkgs)}")
    return pkgs


def dep_names(dep_field: str) -> list[list[str]]:
    """返回每个依赖的候选包名列表（处理 | 备选与版本约束）。"""
    out = []
    for item in dep_field.split(","):
        item = item.strip()
        if not item:
            continue
        item = re.sub(r"\s*\([^)]*\)", "", item)  # 去版本约束
        item = item.split(":")[0].strip()        # 去 :arch
        alts = [a.strip() for a in item.split("|") if a.strip()]
        if alts:
            out.append(alts)
    return out


def resolve(pkgs: dict[str, dict], seeds: list[str]) -> set[str]:
    wanted: set[str] = set()
    queue = list(seeds)
    while queue:
        name = queue.pop()
        if name in wanted or name not in pkgs:
            continue
        wanted.add(name)
        deps = pkgs[name].get("Depends", "") + ", " + pkgs[name].get("Pre-Depends", "")
        for alts in dep_names(deps):
            chosen = next((a for a in alts if a in pkgs and a not in wanted), None)
            if chosen:
                queue.append(chosen)
    return wanted


def main() -> int:
    pkgs = fetch_index()
    closure = resolve(pkgs, SEED)
    print(f"closure ({len(closure)}): {sorted(closure)}")
    for name in sorted(closure):
        meta = pkgs[name]
        fn = meta["Filename"]
        deb = WORK / Path(fn).name
        if not deb.exists():
            url = f"{MIRROR}/{fn}"
            print("download", name, url)
            urllib.request.urlretrieve(url, deb)
        subprocess.run(["dpkg-deb", "-x", str(deb), str(LIBS)], check=True)
    print("extracted to", LIBS)
    return 0


if __name__ == "__main__":
    sys.exit(main())
