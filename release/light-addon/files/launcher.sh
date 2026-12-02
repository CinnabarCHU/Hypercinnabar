#!/bin/bash
# Finder entry point. No shell profile, global PATH or system packages are edited.
cd -- "$(dirname -- "$0")" || exit 1
action='@ACTION@'
python=''
for candidate in "${ACYCLE_PYTHON:-}" "$PWD/.venv/bin/python" python3.13 python3.12 python3.11 python3 /Library/Frameworks/Python.framework/Versions/3.13/bin/python3 /Library/Frameworks/Python.framework/Versions/3.12/bin/python3 /opt/homebrew/bin/python3; do
    [ -n "$candidate" ] || continue
    if "$candidate" -I -c 'import sys; sys.exit(sys.version_info < (3,11))' >/dev/null 2>&1; then
        python="$candidate"
        break
    fi
done
if [ -z "$python" ]; then
    printf '需要 Python 3.11 或更新版本，建议 3.12 / 3.13。\n请参阅 README.zh-CN.md。\n'
    read -r -p '已有 Python 的完整路径（不加引号，回车退出）：' python
    [ -n "$python" ] || exit 1
fi
"$python" -I setup.py "$action" --interactive "$@"
status=$?
printf '\n'
read -r -p '按回车关闭此窗口。' _
exit "$status"
