#!/bin/bash
cd -- "$(dirname -- "$0")" || exit 1
if [ "$#" -gt 0 ]; then
    target="$1"
else
    target=$(/usr/bin/osascript -e 'POSIX path of (choose folder with prompt "选择已安装的 Acycle 轻量包文件夹：包含 Install.command 和 state 的那个目录")') || exit 1
fi
if [ ! -x "$target/.venv/bin/python" ]; then
    printf '这个目录没有已配置的 Acycle Python 环境。请先检查选择的目录。\n'
    read -r -p '按回车关闭。' _
    exit 1
fi
"$target/.venv/bin/python" -I update.py "$target" --interactive
status=$?
printf '\n'
read -r -p '按回车关闭。' _
exit "$status"
