"""Fetch and verify the PaddleOCR-VL-1.8 model archives listed in MODEL_LOCK.json.

Parallel HTTP range download (stdlib only) with resume, then fail-closed
verification of byte size, server Content-MD5 and locked SHA-256. Archives are
extracted into ``<models-root>/<name>/`` only after verification.

Usage:
  python fetch_models.py --lock locks/vl18/MODEL_LOCK.json --root <models-root> [--only NAME] [--no-extract]
"""
from __future__ import annotations

import argparse
import base64
import concurrent.futures as cf
import hashlib
import json
import os
import shutil
import sys
import tarfile
import time
import urllib.request
from pathlib import Path

CHUNK = 8 * 1024 * 1024


def _head(url: str) -> dict:
    req = urllib.request.Request(url, method="HEAD")
    with urllib.request.urlopen(req, timeout=60) as r:
        return {k.lower(): v for k, v in r.headers.items()}


def _fetch_range(url: str, part: Path, start: int, end: int, retries: int = 8) -> None:
    want = end - start + 1
    for attempt in range(retries):
        have = part.stat().st_size if part.exists() else 0
        if have == want:
            return
        if have > want:
            part.unlink()
            have = 0
        req = urllib.request.Request(url, headers={"Range": f"bytes={start + have}-{end}"})
        try:
            with urllib.request.urlopen(req, timeout=120) as r, open(part, "ab") as fh:
                if r.status != 206:
                    raise RuntimeError(f"server ignored Range (status {r.status})")
                while True:
                    buf = r.read(1 << 20)
                    if not buf:
                        break
                    fh.write(buf)
        except Exception as exc:  # retried; final size check below is authoritative
            print(f"  range {start}-{end} attempt {attempt + 1}: {exc!r}", flush=True)
            time.sleep(min(30, 2 ** attempt))
    if not part.exists() or part.stat().st_size != want:
        raise RuntimeError(f"range {start}-{end} incomplete")


def download(url: str, dst: Path, size: int, workers: int) -> None:
    if dst.exists() and dst.stat().st_size == size:
        return
    parts_dir = dst.with_name(dst.name + ".parts")
    parts_dir.mkdir(parents=True, exist_ok=True)
    ranges = [(s, min(s + CHUNK, size) - 1) for s in range(0, size, CHUNK)]
    t0 = time.time()
    with cf.ThreadPoolExecutor(max_workers=workers) as ex:
        futs = {ex.submit(_fetch_range, url, parts_dir / f"{i:06d}", s, e): i for i, (s, e) in enumerate(ranges)}
        done = 0
        for f in cf.as_completed(futs):
            f.result()
            done += 1
            if done % 16 == 0 or done == len(ranges):
                mb = done * CHUNK / 1e6
                print(f"  {dst.name}: {done}/{len(ranges)} chunks, {mb / max(time.time() - t0, 1e-3):.1f} MB/s", flush=True)
    tmp = dst.with_name(dst.name + ".tmp")
    with open(tmp, "wb") as out:
        for i in range(len(ranges)):
            with open(parts_dir / f"{i:06d}", "rb") as fh:
                shutil.copyfileobj(fh, out, 1 << 22)
    tmp.replace(dst)
    # Windows Defender may briefly hold the just-written parts; retry cleanup.
    for _ in range(10):
        try:
            shutil.rmtree(parts_dir)
            break
        except PermissionError:
            time.sleep(2)


def digests(path: Path) -> tuple[str, str]:
    sha, md5 = hashlib.sha256(), hashlib.md5()
    with open(path, "rb") as fh:
        while True:
            b = fh.read(1 << 22)
            if not b:
                break
            sha.update(b)
            md5.update(b)
    return sha.hexdigest(), base64.b64encode(md5.digest()).decode()


def safe_extract(archive: Path, dest: Path) -> None:
    dest_parent = dest.parent.resolve()
    mode = "r:gz" if archive.name.endswith(".gz") else "r:"
    with tarfile.open(archive, mode) as tf:
        for m in tf.getmembers():
            target = (dest_parent / m.name).resolve()
            if dest_parent not in target.parents and target != dest_parent:
                raise RuntimeError(f"unsafe path in archive: {m.name}")
            if m.issym() or m.islnk():
                raise RuntimeError(f"link entry refused: {m.name}")
        tf.extractall(dest_parent, filter="data")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--lock", required=True)
    ap.add_argument("--root", required=True)
    ap.add_argument("--only", action="append")
    ap.add_argument("--workers", type=int, default=12)
    ap.add_argument("--no-extract", action="store_true")
    args = ap.parse_args()

    lock = json.loads(Path(args.lock).read_text(encoding="utf-8"))
    root = Path(args.root)
    (root / "archives").mkdir(parents=True, exist_ok=True)
    rc = 0
    for name, art in lock["archives"].items():
        if args.only and name not in args.only:
            continue
        dst = root / "archives" / art["file"]
        print(f"[{name}] {art['url']}", flush=True)
        download(art["url"], dst, art["bytes"], args.workers)
        sha, md5 = digests(dst)
        ok = dst.stat().st_size == art["bytes"] and md5 == art["content_md5_b64"]
        if art.get("sha256"):
            ok = ok and sha == art["sha256"]
        print(f"  bytes={dst.stat().st_size} md5={md5} sha256={sha} -> {'OK' if ok else 'MISMATCH'}", flush=True)
        if not ok:
            rc = 1
            continue
        if not args.no_extract and art.get("extract_dir"):
            out = root / art["extract_dir"]
            if not out.exists():
                safe_extract(dst, out)
            if not out.exists():
                print(f"  extract did not produce {out}", flush=True)
                rc = 1
    return rc


if __name__ == "__main__":
    sys.exit(main())
