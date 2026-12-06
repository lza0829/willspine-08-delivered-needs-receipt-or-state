#!/usr/bin/env bash
# 本沙箱无 root、系统缺 Chromium 运行库与中文字体；
# 这些库由 fetch_browser_libs.py 解包到 /tmp/pwlibs，字体配置在 /tmp/pwlibs/fonts-min.conf。
# 在标准 docker-compose 部署里不需要本脚本（走查由浏览器/接口直接进行）。
set -euo pipefail
LIBDIR=/tmp/pwlibs/usr/lib/x86_64-linux-gnu:/tmp/pwlibs/lib/x86_64-linux-gnu:/tmp/pwlibs/usr/lib
export LD_LIBRARY_PATH="${LIBDIR}${LD_LIBRARY_PATH:+:${LD_LIBRARY_PATH}}"
export FONTCONFIG_FILE=/tmp/pwlibs/fonts-min.conf
exec /workspace/.venv/bin/python /workspace/walkthrough/browser_walkthrough.py "$@"
