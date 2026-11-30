"""Archive the already-built public Acycle preview without rebuilding it."""
import base64
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import time
import urllib.request
import zipfile

REPO = "CinnabarCHU/Hypercinnabar"
SOURCE = "06884cd1309f0d59ad942f02dad02957053a24fc"
TAG = "acycle-harness-portable-v0.7.1"
RUN = 45571381745
ITEMS = [
    (15002731507, RUN, "4472bde06098f8c7655a7c04cc2ada81d8b8003b52184b3b065d586f70c04df2", "portable-wrapper.zip"),
    (15002906309, RUN, "21b2d2f89bdfcd8f3df89afdaa056a688faee0f465b304c9ad55c0db82f255e7", "Acycle_Portable_0.7.1_validation_receipts.zip"),
    (14828515569, 45193226531, "3beb99c1fefa1d90d434c564c933f926fe2cdbe7a127f408e4592f6b64ff1830", "Acycle_GUI_Harness_build_input_514d059.zip"),
]


def gh(*args):
    return subprocess.check_output(["gh", *args], text=True)


def api(path):
    separator = "&" if "?" in path else "?"
    return json.loads(gh("api", path + separator + "_verification=" + str(time.time_ns()), "-H", "Cache-Control: no-cache"))


def sha256(path):
    digest = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(8 * 1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def release():
    matches = [r for r in api(f"repos/{REPO}/releases?per_page=100") if r["tag_name"] == TAG]
    assert len(matches) <= 1
    return matches[0] if matches else None


def main():
    assert os.environ["GITHUB_REPOSITORY"] == REPO
    root = Path(os.environ["RUNNER_TEMP"]) / "acycle-release-archive"
    root.mkdir(exist_ok=True)
    payload = root / "assets"
    payload.mkdir(exist_ok=True)
    prior = release()
    if prior:
        assert prior["target_commitish"] == SOURCE, "Existing release points to a different source"

    sources = []
    for artifact_id, run_id, expected_sha, filename in ITEMS:
        metadata = api(f"repos/{REPO}/actions/artifacts/{artifact_id}")
        assert not metadata["expired"], "Source artifact has expired"
        assert metadata["workflow_run"]["id"] == run_id
        assert metadata.get("digest") in (None, "sha256:" + expected_sha)
        destination = root / filename if filename == "portable-wrapper.zip" else payload / filename
        with destination.open("wb") as stream:
            subprocess.run(["gh", "api", f"repos/{REPO}/actions/artifacts/{artifact_id}/zip"], stdout=stream, check=True)
        assert sha256(destination) == expected_sha, f"Source checksum mismatch: {filename}"
        assert destination.stat().st_size == metadata["size_in_bytes"]
        with zipfile.ZipFile(destination) as archive:
            assert archive.testzip() is None, f"Invalid source ZIP: {filename}"
        sources.append({"artifact_id": artifact_id, "name": metadata["name"], "run_id": run_id,
                        "artifact_archive_sha256": expected_sha, "artifact_archive_bytes": destination.stat().st_size})
        print(f"Verified source artifact {artifact_id}: {filename}", flush=True)

    package = payload / "Acycle_Harness_Portable_0.7.1_arm64.zip"
    with zipfile.ZipFile(root / "portable-wrapper.zip") as wrapper:
        matches = [n for n in wrapper.namelist() if n.rsplit("/", 1)[-1] == package.name]
        assert len(matches) == 1, "Expected exactly one original portable ZIP"
        with wrapper.open(matches[0]) as source, package.open("wb") as destination:
            shutil.copyfileobj(source, destination, 8 * 1024 * 1024)

    prefix = "Acycle_Harness_Portable_0.7.1_arm64/"
    with zipfile.ZipFile(package) as archive:
        assert archive.testzip() is None, "Portable ZIP CRC validation failed"
        names = set(archive.namelist())
        assert prefix + "portable.json" in names
        assert any(n.startswith(prefix + "Acycle Harness.app/Contents/MacOS/") for n in names)
        assert not any(n.startswith(prefix + "State/") and not n.endswith("/") for n in names), "Unexpected saved session state"
        checks = {}
        for name in ["app-smoke.json", "local-tests-done.json"]:
            value = json.loads(archive.read(prefix + "Validation/" + name))
            assert value["status"] == "passed", f"Original validation did not pass: {name}"
            checks[name] = value["status"]
        (payload / "VALIDATION.md").write_bytes(archive.read(prefix + "VALIDATION.md"))
        embedded_provenance = json.loads(archive.read(prefix + "Validation/provenance.json"))

    readme = api(f"repos/{REPO}/contents/migration/poc/portable_macos/README.zh-CN.md?ref={SOURCE}")
    (payload / "README.zh-CN.md").write_bytes(base64.b64decode(readme["content"]))
    archive_record = {
        "repository": REPO, "tag": TAG, "source_commit": SOURCE,
        "source_build_run": f"https://github.com/{REPO}/actions/runs/{RUN}",
        "archive_method": "Original nested portable ZIP copied byte-for-byte; no rebuild or repackaging",
        "portable_zip_sha256": sha256(package), "portable_zip_bytes": package.stat().st_size,
        "source_artifacts": sources, "original_validation": checks,
        "embedded_build_provenance": embedded_provenance,
        "requirements": {"cpu": "Apple Silicon arm64", "minimum_macos": "13.5", "matlab": "Existing licensed MATLAB R2024a with required toolboxes and Java", "runtime_only": False},
    }
    (payload / "ARCHIVE_PROVENANCE.json").write_text(json.dumps(archive_record, ensure_ascii=False, indent=2) + "\n")
    asset_paths = sorted(payload.iterdir())
    checksums = "".join(f"{sha256(path)}  {path.name}\n" for path in asset_paths)
    (payload / "SHA256SUMS").write_text(checksums)
    asset_paths = sorted(payload.iterdir())
    expected = {p.name: {"sha256": sha256(p), "bytes": p.stat().st_size} for p in asset_paths}

    notes = root / "release-notes.md"
    notes.write_text(f"""Acycle Harness 0.7.1 的 **Apple Silicon macOS 便携试用版**，归档此前已通过 CI 验收的原始安装包。本次不重新构建、不升级版本。

**仍需已有、可启动并获授权的 MATLAB R2024a 及其 Java 环境。此包不是 MATLAB Runtime-only 或完全无 MATLAB 依赖的版本。** 随包提供 Electron、Node、Python、DeepSeek Harness 和 Acycle 插件，启动无需另装 Homebrew、Conda、npm 或 pip 依赖。

- 系统：Apple Silicon（arm64），macOS Ventura **13.5 或更新**；原始 CI 在 macOS 15 运行，未完成 Ventura 实机验收。
- MATLAB 验收使用 Signal Processing、Statistics and Machine Learning、Image Processing Toolboxes。
- 下载 `Acycle_Harness_Portable_0.7.1_arm64.zip`，解压后保持整个文件夹结构，双击其中的 `Acycle Harness.app`。请阅读 `README.zh-CN.md` 和 `VALIDATION.md`。
- 聊天需自行配置模型 API key，按自己的 API 账户计费；包内不含 API key。本地 ad-hoc 签名，未做 Apple Developer ID 公证。
- 实时工具目前覆盖滤波与图像剖面；属于原有 0.7.1 试用交付，不包含后续 Acycle 3.2 迁移成果。

**来源与附件**

- 原始成功构建：[run {RUN}](https://github.com/{REPO}/actions/runs/{RUN})，源码提交 `{SOURCE}`；Release 标签指向该源码提交。
- 主安装 ZIP 从原 Actions artifact 中逐字节取出，没有重新压缩，保留原 `.app` 内容及签名。
- `Acycle_Portable_0.7.1_validation_receipts.zip`：原始构建验收记录。
- `Acycle_GUI_Harness_build_input_514d059.zip`：该构建使用的上游 GUI/Harness 产物，供追溯和重建。
- `ARCHIVE_PROVENANCE.json` 与 `SHA256SUMS`：原 artifact 来源及附件校验值。

安装包、验收记录和构建输入保存在 Release 中；清理 Actions artifacts 不会删除这些 Release 附件。
""")

    if prior is None:
        gh("release", "create", TAG, "--repo", REPO, "--target", SOURCE, "--draft", "--prerelease",
           "--title", "Acycle Harness 0.7.1 — macOS Apple Silicon portable preview", "--notes-file", str(notes))
    current = release()
    assert current and current["target_commitish"] == SOURCE
    existing = {a["name"]: a for a in current["assets"]}
    for path in asset_paths:
        if path.name in existing:
            asset = existing[path.name]
            assert asset["size"] == expected[path.name]["bytes"]
            assert asset.get("digest") in (None, "sha256:" + expected[path.name]["sha256"])
        else:
            assert current["draft"], "Refusing to modify an already published incomplete release"
            gh("release", "upload", TAG, str(path), "--repo", REPO)

    current = release()
    by_name = {a["name"]: a for a in current["assets"]}
    assert set(by_name) == set(expected), "Unexpected or missing release assets"
    for name, value in expected.items():
        asset = by_name[name]
        assert asset["size"] == value["bytes"]
        assert asset.get("digest") in (None, "sha256:" + value["sha256"])
        # Verify server-stored bytes before making the draft public.
        temporary = root / "verify-asset.bin"
        with temporary.open("wb") as stream:
            subprocess.run(["gh", "api", f"repos/{REPO}/releases/assets/{asset['id']}",
                            "-H", "Accept: application/octet-stream"], stdout=stream, check=True)
        assert sha256(temporary) == value["sha256"], f"Uploaded content mismatch: {name}"
        temporary.unlink()
        print(f"Verified stored release asset: {name}", flush=True)

    if current["draft"]:
        gh("release", "edit", TAG, "--repo", REPO, "--draft=false", "--prerelease", "--latest=false")
    current = release()
    assert current and not current["draft"] and current["prerelease"]
    # Confirm that public users can download the exact bytes without credentials.
    for asset in current["assets"]:
        value = expected[asset["name"]]
        digest = hashlib.sha256()
        count = 0
        request = urllib.request.Request(asset["browser_download_url"], headers={"User-Agent": "Acycle-release-verifier"})
        with urllib.request.urlopen(request, timeout=120) as response:
            while block := response.read(8 * 1024 * 1024):
                digest.update(block)
                count += len(block)
        assert count == value["bytes"] and digest.hexdigest() == value["sha256"]
        value["url"] = asset["browser_download_url"]
        print(f"Verified anonymous download: {asset['name']}", flush=True)

    receipt = {"release_url": current["html_url"], "tag": TAG, "source_commit": SOURCE,
               "assets": expected, "original_artifacts_deleted": False, "verified": True}
    print("PUBLISH_RECEIPT_JSON=" + json.dumps(receipt, ensure_ascii=False), flush=True)
    with open(os.environ["GITHUB_STEP_SUMMARY"], "a") as summary:
        summary.write(f"Published and verified [{TAG}]({current['html_url']}). All {len(expected)} assets passed SHA-256 validation after anonymous download.\n\n")
        summary.write("Original artifacts remain untouched. MATLAB R2024a and macOS 13.5+ are still required.\n")


if __name__ == "__main__":
    main()
