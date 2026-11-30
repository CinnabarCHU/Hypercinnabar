"""Delete Actions artifacts only, after confirming the preserved public release."""
import json
import os
import time
import urllib.error
import urllib.request

REPO = os.environ["GITHUB_REPOSITORY"]
ALLOWED = {"CinnabarCHU/Hypercinnabar", "CinnabarCHU/_Codex"}
TAG = "acycle-harness-portable-v0.7.1"
SOURCE = "06884cd1309f0d59ad942f02dad02957053a24fc"
assert REPO in ALLOWED


def api(path, method="GET"):
    assert path.startswith("repos/") and not path.startswith("//")
    if method == "DELETE":
        expected = f"repos/{REPO}/actions/artifacts/"
        assert path.startswith(expected) and path[len(expected):].isdigit(), "Only artifact deletion is permitted"
    else:
        assert method == "GET", "No other write operations are permitted"
        path += ("&" if "?" in path else "?") + "_verification=" + str(time.time_ns())
    request = urllib.request.Request("https://api.github.com/" + path, method=method, headers={
        "Authorization": "Bearer " + os.environ["GH_TOKEN"],
        "Accept": "application/vnd.github+json", "User-Agent": "repository-artifact-maintenance",
        "X-GitHub-Api-Version": "2022-11-28",
        "Cache-Control": "no-cache",
    })
    for attempt in range(6):
        try:
            with urllib.request.urlopen(request, timeout=60) as response:
                if method == "DELETE":
                    assert response.status == 204
                    return "deleted"
                return json.load(response)
        except urllib.error.HTTPError as error:
            message = error.read().decode("utf-8", "replace")
            if method == "DELETE" and error.code == 404:
                return "already_absent"
            limited = error.code == 429 or (error.code == 403 and ("rate limit" in message.lower() or error.headers.get("Retry-After")))
            if limited and attempt < 5:
                wait = min(60, max(10, int(error.headers.get("Retry-After", "60"))))
                print(f"API rate limit; waiting {wait} seconds", flush=True)
                time.sleep(wait)
                continue
            raise RuntimeError(f"GitHub {method} {path} failed ({error.code}): {message}") from error
    raise RuntimeError("API retry limit exceeded")


def all_items(kind, key):
    result = []
    page = 1
    while True:
        response = api(f"repos/{REPO}/actions/{kind}?per_page=100&page={page}")
        items = response[key]
        result.extend(items)
        if len(items) < 100:
            break
        page += 1
    assert len({item["id"] for item in result}) == len(result), "Pagination changed; stop before further deletion"
    return result


def main():
    preserved = api(f"repos/CinnabarCHU/Hypercinnabar/releases/tags/{TAG}")
    assert not preserved["draft"] and preserved["target_commitish"] == SOURCE
    assets = {asset["name"]: asset for asset in preserved["assets"]}
    expected = json.loads(os.environ["PRESERVED_RELEASE_ASSETS"])
    for name, metadata in expected.items():
        asset = assets[name]
        assert asset["state"] == "uploaded" and asset["size"] == metadata["bytes"]
        assert asset.get("digest") == "sha256:" + metadata["sha256"], f"Release digest mismatch: {name}"
    print("Preserved release gate passed: " + preserved["html_url"], flush=True)

    runs_before = {run["id"] for run in all_items("runs", "workflow_runs")}
    print("RUN_IDS_BEFORE=" + json.dumps(sorted(runs_before)), flush=True)
    deleted = []
    absent = []
    remaining = []
    for sweep in range(5):
        # Snapshot all pages before deleting: deletion must not shift pagination.
        inventory = all_items("artifacts", "artifacts")
        print(f"Sweep {sweep + 1}: {len(inventory)} artifacts, {sum(item['size_in_bytes'] for item in inventory)} bytes", flush=True)
        if not inventory:
            remaining = []
            break
        for artifact in inventory:
            artifact_id = artifact["id"]
            assert isinstance(artifact_id, int) and artifact_id > 0
            result = api(f"repos/{REPO}/actions/artifacts/{artifact_id}", "DELETE")
            record = {"id": artifact_id, "name": artifact["name"], "bytes": artifact["size_in_bytes"],
                      "run_id": (artifact.get("workflow_run") or {}).get("id")}
            (deleted if result == "deleted" else absent).append(record)
            print("ARTIFACT_" + result.upper() + "=" + json.dumps(record, ensure_ascii=False), flush=True)
            time.sleep(0.85)
        remaining = all_items("artifacts", "artifacts")
        if not remaining:
            break
    assert not remaining, "Artifacts remain after cleanup; see logs"
    final_count = api(f"repos/{REPO}/actions/artifacts?per_page=1")["total_count"]
    assert final_count == 0, "New artifacts appeared during cleanup"
    runs_after = {run["id"] for run in all_items("runs", "workflow_runs")}
    missing = sorted(runs_before - runs_after)
    assert not missing, f"Workflow run inventory changed unexpectedly: {missing}"
    receipt = {
        "repository": REPO, "preserved_release_url": preserved["html_url"],
        "deleted_artifacts": len(deleted), "deleted_bytes": sum(item["bytes"] for item in deleted),
        "already_absent_artifacts": len(absent), "remaining_artifacts": final_count,
        "runs_before": len(runs_before), "runs_after": len(runs_after),
        "missing_run_ids": missing, "run_or_log_delete_requests": 0,
        "cleanup_run_id": int(os.environ["GITHUB_RUN_ID"]),
    }
    print("CLEANUP_RECEIPT_JSON=" + json.dumps(receipt, ensure_ascii=False), flush=True)
    with open(os.environ["GITHUB_STEP_SUMMARY"], "a") as summary:
        summary.write(f"Deleted {len(deleted)} Actions artifacts ({receipt['deleted_bytes']:,} bytes). Remaining artifacts: **0**.\n\n")
        summary.write(f"All {len(runs_before)} workflow runs present before cleanup remain present. No run or log deletion endpoint was called.\n\n")
        summary.write(f"Preserved release: {preserved['html_url']}\n")


if __name__ == "__main__":
    main()
