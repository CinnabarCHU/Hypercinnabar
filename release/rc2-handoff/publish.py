"""Attach verified handoff documentation without replacing the RC2 software."""
import hashlib
import json
from pathlib import Path
import subprocess

REPO = "CinnabarCHU/Hypercinnabar"
TAG = "acycle-3.1.1-harness-v0.7.2-rc.2"
PIN = "ea52d064b83b3438d40a7647a25395472ec8861c"
HERE = Path(__file__).resolve().parent


def gh(*args):
    return subprocess.check_output(["gh", *args], text=True)


def main():
    release = json.loads(gh("api", f"repos/{REPO}/releases/tags/{TAG}"))
    assert not release["draft"] and release["prerelease"]
    assert release["target_commitish"] == PIN
    ref = json.loads(gh("api", f"repos/{REPO}/git/ref/tags/{TAG}"))
    obj = ref["object"]
    if obj["type"] == "tag":
        obj = json.loads(gh("api", f"repos/{REPO}/git/tags/{obj['sha']}"))["object"]
    assert obj["type"] == "commit" and obj["sha"] == PIN
    report = json.loads((HERE / "VERIFICATION_20261202.json").read_text())
    existing = {a["name"]: a for a in release["assets"]}
    for name, check in report["archives"].items():
        asset = existing[name]
        assert asset["size"] == check["bytes"], name
        assert asset["digest"] == "sha256:" + check["sha256"], name
    original = {name: (a["id"], a["size"], a["digest"]) for name, a in existing.items()}
    files = [HERE / "QUICKSTART_0.7.2_RC2.zh-CN.md", HERE / "VERIFICATION_20261202.json"]
    for path in files:
        digest = "sha256:" + hashlib.sha256(path.read_bytes()).hexdigest()
        if path.name in existing:
            assert existing[path.name]["digest"] == digest, "Different existing attachment"
        else:
            subprocess.run(["gh", "release", "upload", TAG, str(path), "--repo", REPO], check=True)
    marker = "<!-- rc2-handoff-20261202 -->"
    if marker not in (release["body"] or ""):
        base = f"https://github.com/{REPO}/releases/download/{TAG}"
        notes = (release["body"] or "").rstrip() + "\n\n" + marker + "\n\n"
        notes += "## 2026-12-02 下载与启动复核\n\n"
        notes += f"请先阅读 [中文快速启动说明]({base}/QUICKSTART_0.7.2_RC2.zh-CN.md)。Apple Silicon 用户下载具名的 `macOS_arm64.zip`，不要使用 GitHub 自动生成的 Source code ZIP 作为安装包。\n\n"
        notes += "**便携版自带 Python、Node 和聊天宿主，仍需本机有许可的 MATLAB；最低系统声明为 macOS 13.5。macOS 13.2.1 尚未完成实机验收。**\n\n"
        notes += f"三个原始 ZIP 的 SHA-256、CRC 和源码清单已重新核验；随包 wheel 的独立 MCP 初始化、目录及查询检查通过。[本次复核记录]({base}/VERIFICATION_20261202.json)。未替换安装 ZIP 或移动标签，本轮没有重新运行 MATLAB 或真实模型 API。\n"
        temp = HERE / "release-notes.generated.md"
        temp.write_text(notes)
        subprocess.run(["gh", "release", "edit", TAG, "--repo", REPO, "--notes-file", str(temp)], check=True)
    final = json.loads(gh("api", f"repos/{REPO}/releases/tags/{TAG}"))
    assets = {a["name"]: a for a in final["assets"]}
    for name, identity in original.items():
        assert (assets[name]["id"], assets[name]["size"], assets[name]["digest"]) == identity
    for path in files:
        assert assets[path.name]["digest"] == "sha256:" + hashlib.sha256(path.read_bytes()).hexdigest()
    assert marker in final["body"]
    print("Verified RC2 handoff attachments; original release assets and target preserved.")


if __name__ == "__main__":
    main()
