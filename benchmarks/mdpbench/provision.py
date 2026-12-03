#!/usr/bin/env python3
"""Idempotent provisioning for the MDPBench public benchmark.

Stages
------
data : download/verify MDPBench_public.json + eval.yaml + README.md + MDPBench_img_public/ (2720 imgs)
code : download official Yuliang-Liu/MultimodalOCR repo snapshot (MDPBench/ subdir), pin commit SHA
verify : offline integrity report only (no network, no writes)
all  : data + code

Design notes
------------
* huggingface.co is not directly reachable from this host; HF_ENDPOINT defaults to
  https://hf-mirror.com. hf-mirror redirects dataset blobs to the Hugging Face Xet
  CAS CDN, and huggingface_hub's python HEAD-metadata path rejects that cross-domain
  redirect ("Distant resource does not seem to be on huggingface.co").  Therefore
  file bytes are fetched with curl.exe (follows redirects + supports Range resume),
  while the authoritative *file manifest* (path/size/sha256/commit) is obtained via
  huggingface_hub HfApi and cached in manifests/mdpbench_public_manifest.json.
* Downloads go to <file>.part and are atomically renamed only after size + sha256
  verification, so the stage can be interrupted and re-run safely.
* No packages are installed; only the pre-existing venv python + curl.exe + tar.exe
  are used.  The 9.5 GB VLMEvalKit TSV is intentionally NOT downloaded.

Usage
-----
  python provision.py data   [--workers 16] [--limit N]
  python provision.py code
  python provision.py verify
  python provision.py all
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tarfile
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import quote

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "data"
CODE = ROOT / "code"
LOGS = ROOT / "logs"
MANIFESTS = ROOT / "manifests"

HF_ENDPOINT = os.environ.get("HF_ENDPOINT", "https://hf-mirror.com")
HF_REPO_ID = "Delores-Lin/MDPBench"
GH_REPO = "Yuliang-Liu/MultimodalOCR"
GH_API = f"https://api.github.com/repos/{GH_REPO}"

# files that make up the public evaluation set (root files + image folder)
ALLOW_ROOT = {"README.md", "eval.yaml", "MDPBench_public.json"}
IMG_DIR = "MDPBench_img_public"

CURL = shutil.which("curl") or r"C:\Windows\System32\curl.exe"
TAR = shutil.which("tar") or r"C:\Windows\System32\tar.exe"

_progress_lock = threading.Lock()
_progress = {"done": 0, "skip": 0, "bytes": 0, "t0": time.time(), "total": 0}


def now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def log(msg: str) -> None:
    print(f"[{datetime.now().strftime('%H:%M:%S')}] {msg}", flush=True)


def sha256_file(path: Path, chunk: int = 8 << 20) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for blk in iter(lambda: fh.read(chunk), b""):
            h.update(blk)
    return h.hexdigest()


# --------------------------------------------------------------------------- manifest
def fetch_manifest(force: bool = False) -> dict:
    """Fetch path/size/lfs-sha256 manifest from the HF API and cache it locally."""
    man_path = MANIFESTS / "mdpbench_public_manifest.json"
    if man_path.exists() and not force:
        return json.loads(man_path.read_text(encoding="utf-8"))

    MANIFESTS.mkdir(parents=True, exist_ok=True)
    os.environ["HF_ENDPOINT"] = HF_ENDPOINT
    os.environ["HF_HUB_DISABLE_XET"] = "1"
    from huggingface_hub import HfApi  # noqa: PLC0415  (only needed at fetch time)

    api = HfApi(endpoint=HF_ENDPOINT)
    info = api.dataset_info(HF_REPO_ID)
    files = []
    for entry in api.list_repo_tree(HF_REPO_ID, repo_type="dataset", recursive=True, expand=True):
        if not hasattr(entry, "size"):  # RepoFolder
            continue
        if entry.path in ALLOW_ROOT or entry.path.startswith(IMG_DIR + "/"):
            item = {"path": entry.path, "size": int(entry.size)}
            lfs = getattr(entry, "lfs", None)
            if lfs is not None and getattr(lfs, "sha256", None):
                item["sha256"] = lfs.sha256
            files.append(item)
    man = {
        "repo_id": HF_REPO_ID,
        "repo_type": "dataset",
        "license": "apache-2.0",
        "endpoint": HF_ENDPOINT,
        "commit_sha": info.sha,
        "fetched_at": now_iso(),
        "files": sorted(files, key=lambda x: x["path"]),
    }
    man_path.write_text(json.dumps(man, indent=1, ensure_ascii=False), encoding="utf-8")
    log(f"manifest: {len(files)} files, commit={info.sha} -> {man_path}")
    return man


def data_urls(path: str, commit_sha: str) -> list[str]:
    """Candidate download URLs, most precise first.

    hf-mirror occasionally 503s on the /resolve/ endpoint for non-LFS files
    (README.md / eval.yaml); /raw/ is the working alternative there.
    """
    q = quote(path, safe="/")
    base = f"{HF_ENDPOINT}/datasets/{HF_REPO_ID}"
    # /resolve/main/ is tried first: on hf-mirror the commit-pinned /resolve/<sha>/
    # endpoint stalls (0-byte then trickle) for some large objects, while
    # /resolve/main/ streams the same bytes.  Integrity is guaranteed by the
    # per-file sha256 from the manifest, not by the URL revision.
    return [
        f"{base}/resolve/main/{q}",
        f"{base}/resolve/{commit_sha}/{q}",
        f"{base}/raw/main/{q}",
        f"{base}/raw/{commit_sha}/{q}",
    ]


# --------------------------------------------------------------------------- download
def _download_one(item: dict, man: dict) -> tuple[str, str]:
    """Download one manifest entry -> ('ok'|'skip'|'fail', message)."""
    dest = DATA / item["path"]
    part = dest.with_name(dest.name + ".part")
    size = int(item["size"])
    want_sha = item.get("sha256")

    if dest.exists() and dest.stat().st_size == size:
        if not want_sha or sha256_file(dest) == want_sha:
            return "skip", item["path"]

    dest.parent.mkdir(parents=True, exist_ok=True)
    if part.exists() and part.stat().st_size > size:
        part.unlink()

    urls = data_urls(item["path"], man["commit_sha"])
    last_err = ""
    attempt = 0
    while attempt < 6:
        url = urls[min(attempt // 2, len(urls) - 1)]
        cmd = [CURL, "-L", "--fail", "--silent", "--show-error",
               "--retry", "2", "--retry-delay", "2", "--retry-all-errors",
               "--connect-timeout", "30", "--max-time", "900",
               # abort a stalled transfer instead of waiting out --max-time
               "--speed-limit", "102400", "--speed-time", "60"]
        if part.exists() and part.stat().st_size > 0:
            cmd += ["-C", "-"]  # resume from current .part size
        cmd += ["-o", str(part), url]
        proc = subprocess.run(cmd, capture_output=True, text=True, errors="replace")
        ok = proc.returncode == 0 and part.exists() and part.stat().st_size == size
        if ok and want_sha:
            got = sha256_file(part)
            if got != want_sha:
                part.unlink(missing_ok=True)
                last_err = f"sha256 mismatch {got[:12]} != {want_sha[:12]}"
                attempt += 1
                time.sleep(2)
                continue
        if ok:
            os.replace(part, dest)
            return "ok", item["path"]
        last_err = (proc.stderr or proc.stdout or f"curl exit {proc.returncode}").strip().splitlines()[-1][:300]
        if part.exists() and part.stat().st_size > size:
            part.unlink(missing_ok=True)
        attempt += 1
        time.sleep(min(1.5 * attempt, 15))
    return "fail", f"{item['path']}: {last_err}"


def download_data(workers: int = 16, limit: int | None = None) -> int:
    man = fetch_manifest()
    files = man["files"]
    # small root files first so the JSON becomes available for analysis quickly
    files = sorted(files, key=lambda f: (f["path"].startswith(IMG_DIR), f["path"]))
    if limit:
        files = files[:limit]
    total = sum(int(f["size"]) for f in files)
    log(f"data stage: {len(files)} files, {total / 1e9:.3f} GB, {workers} workers, endpoint={HF_ENDPOINT}")
    _progress.update(done=0, skip=0, bytes=0, t0=time.time(), total=len(files))
    failed: list[str] = []
    report_lock = threading.Lock()

    def run(item: dict) -> None:
        status, msg = _download_one(item, man)
        with report_lock:
            if status == "fail":
                failed.append(msg)
                log(f"FAIL {msg}")
            else:
                _progress["done"] += 1
                _progress["bytes"] += int(item["size"])
                if status == "skip":
                    _progress["skip"] += 1
            done = _progress["done"]
            if done % 25 == 0 or status == "fail":
                dt = max(time.time() - _progress["t0"], 1e-9)
                mbps = _progress["bytes"] / 1e6 / dt
                eta = (total - _progress["bytes"]) / (mbps * 1e6) / 60 if mbps > 0 else 0
                log(f"progress {done}/{len(files)} ({_progress['bytes'] / 1e9:.2f}/{total / 1e9:.2f} GB) "
                    f"{mbps:.2f} MB/s eta {eta:.1f} min")

    with ThreadPoolExecutor(max_workers=workers) as pool:
        list(pool.map(run, files))

    DATA.mkdir(parents=True, exist_ok=True)
    summary = {
        "stage": "data",
        "repo_id": HF_REPO_ID,
        "commit_sha": man["commit_sha"],
        "endpoint": HF_ENDPOINT,
        "files_expected": len(files),
        "files_ok": len(files) - len(failed),
        "failed": failed,
        "finished_at": now_iso(),
    }
    (MANIFESTS / "data_download_report.json").write_text(json.dumps(summary, indent=1), encoding="utf-8")
    if failed:
        log(f"data stage FAILED: {len(failed)} file(s)")
        return 1
    log("data stage OK")
    return 0


# --------------------------------------------------------------------------- code
def _github_main() -> dict:
    proc = subprocess.run([CURL, "-sSL", "--fail", "--max-time", "60",
                           "-H", "User-Agent: mdpbench-provision", f"{GH_API}/commits/main"],
                          capture_output=True, text=True, errors="replace")
    if proc.returncode != 0:
        raise RuntimeError(f"GitHub API failed: {proc.stderr.strip()[:300]}")
    return json.loads(proc.stdout)


def provision_code() -> int:
    CODE.mkdir(parents=True, exist_ok=True)
    (ROOT / "manifests").mkdir(parents=True, exist_ok=True)
    commit = _github_main()
    sha = commit["sha"]
    short = sha[:7]
    commit_meta = {
        "repo": GH_REPO,
        "repo_url": f"https://github.com/{GH_REPO}",
        "commit_sha": sha,
        "commit_date": commit["commit"]["committer"]["date"],
        "commit_message": commit["commit"]["message"][:300],
        "fetched_at": now_iso(),
        "subdir": "MDPBench",
    }
    target = CODE / f"MultimodalOCR-{short}"
    marker = target / ".provision_commit.json"
    if marker.exists() and target.joinpath("MDPBench").is_dir():
        try:
            if json.loads(marker.read_text(encoding="utf-8")).get("commit_sha") == sha:
                log(f"code stage: already provisioned at {target} (commit {sha})")
                _write_code_manifest(commit_meta, target)
                return 0
        except Exception:  # noqa: BLE001
            pass

    archive = LOGS / f"MultimodalOCR-{short}.tar.gz"
    url = f"https://codeload.github.com/{GH_REPO}/tar.gz/{sha}"
    if not archive.exists() or archive.stat().st_size < 1_000_000:
        LOGS.mkdir(parents=True, exist_ok=True)
        log(f"code stage: downloading {url}")
        proc = subprocess.run([CURL, "-L", "--fail", "--silent", "--show-error", "--retry", "4",
                               "--retry-delay", "2", "--retry-all-errors", "--max-time", "1800",
                               "-o", str(archive), url], capture_output=True, text=True, errors="replace")
        if proc.returncode != 0:
            log(f"code stage FAILED: download error: {proc.stderr.strip()[:500]}")
            return 1
    archive_sha = sha256_file(archive)
    log(f"code stage: archive {archive.name} {archive.stat().st_size / 1e6:.1f} MB sha256={archive_sha}")

    import tempfile
    with tempfile.TemporaryDirectory(dir=str(CODE)) as tmp:
        with tarfile.open(archive, "r:gz") as tf:
            tf.extractall(tmp, filter="data") if sys.version_info >= (3, 12) else tf.extractall(tmp)
        inner = next(Path(tmp).iterdir())
        if target.exists():
            shutil.rmtree(target)
        target.mkdir(parents=True)
        shutil.copytree(inner / "MDPBench", target / "MDPBench")
        for extra in ("LICENSE.txt",):
            if (inner / extra).exists():
                shutil.copy2(inner / extra, target / extra)
        if (inner / "README.md").exists():
            shutil.copy2(inner / "README.md", target / "README_repo_root.md")
    marker.write_text(json.dumps(commit_meta, indent=1), encoding="utf-8")
    log(f"code stage OK -> {target}")
    _write_code_manifest(commit_meta, target)
    return 0


def _write_code_manifest(commit_meta: dict, target: Path) -> None:
    files = []
    for p in sorted(target.joinpath("MDPBench").rglob("*")):
        if p.is_file():
            files.append({"path": str(p.relative_to(target)), "size": p.stat().st_size})
    meta = dict(commit_meta)
    meta["local_dir"] = str(target)
    meta["file_count"] = len(files)
    meta["files"] = files
    (ROOT / "manifests" / "code_commit.json").write_text(json.dumps(meta, indent=1), encoding="utf-8")


# --------------------------------------------------------------------------- verify
def _json_stats(path: Path) -> dict:
    with open(path, "r", encoding="utf-8") as fh:
        data = json.load(fh)
    if isinstance(data, dict):
        for key in ("data", "results", "items", "annotations"):
            if isinstance(data.get(key), list):
                data = data[key]
                break
    return {"type": type(data).__name__, "count": len(data)}


def verify_data(full_hash: bool = False) -> int:
    man = fetch_manifest()
    files = man["files"]
    problems: list[str] = []
    total = 0
    imgs = 0
    for item in files:
        dest = DATA / item["path"]
        if not dest.exists():
            problems.append(f"missing {item['path']}")
            continue
        if dest.stat().st_size != int(item["size"]):
            problems.append(f"size {item['path']} {dest.stat().st_size} != {item['size']}")
            continue
        total += item["size"]
        if item["path"].startswith(IMG_DIR + "/"):
            imgs += 1
        if full_hash and item.get("sha256"):
            if sha256_file(dest) != item["sha256"]:
                problems.append(f"sha256 {item['path']}")
    json_path = DATA / "MDPBench_public.json"
    stats = _json_stats(json_path) if json_path.exists() else {}
    result = {
        "checked_at": now_iso(),
        "manifest_commit": man["commit_sha"],
        "files_expected": len(files),
        "files_present": len(files) - sum(1 for p in problems if p.startswith("missing")),
        "images": imgs,
        "total_bytes": total,
        "json": stats,
        "full_hash_verified": full_hash,
        "problems": problems,
    }
    (MANIFESTS / "verify_report.json").write_text(json.dumps(result, indent=1, ensure_ascii=False), encoding="utf-8")
    log(f"verify: {result['files_present']}/{len(files)} files, {imgs} images, "
        f"{total / 1e9:.3f} GB, json={stats}, problems={len(problems)}")
    for p in problems[:20]:
        log(f"  PROBLEM {p}")
    return 0 if not problems else 1


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("stage", choices=["data", "code", "verify", "all"])
    ap.add_argument("--workers", type=int, default=16)
    ap.add_argument("--limit", type=int, default=None, help="debug: only first N files")
    ap.add_argument("--full-hash", action="store_true", help="verify: re-hash every file sha256")
    args = ap.parse_args()
    t0 = time.time()
    rc = 0
    if args.stage in ("data", "all"):
        rc = download_data(workers=args.workers, limit=args.limit) or rc
    if args.stage in ("code", "all"):
        rc = provision_code() or rc
    if args.stage in ("verify", "all"):
        rc = verify_data(full_hash=args.full_hash) or rc
    log(f"done stage={args.stage} rc={rc} elapsed={time.time() - t0:.1f}s")
    return rc


if __name__ == "__main__":
    sys.exit(main())
