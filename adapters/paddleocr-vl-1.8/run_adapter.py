"""PaddleOCR-VL-1.8 adapter: official PaddleOCRVL v1.8 pipeline -> one Markdown per page.

Contract (adapters/README.md): ``run_adapter(img_dir, out_dir, server_url="")``
writes ``out_dir/<image_stem>.md`` (UTF-8) for every page image and the
schema-v2 ``_run_stats.json`` consumed by ``scripts/verify_prediction_set.py``.

VL-1.8 specifics:
* Inference never reads ground truth. Empty model output is written as an empty
  file and flagged ``EMPTY_UNVALIDATED``; only the GT-aware verifier may accept it.
* Per-page evidence (status, sha256, timings, block labels, warp params) lives in
  ``<out_dir>__evidence/`` so nothing extra enters the scorer's input tree.
* The run fingerprint (config, models lock, sources, runtime) is stored in the
  ledger; ``--resume`` refuses a different fingerprint.
* The declared run mode (GPU_FULL_CORE / GPU_HYBRID / CPU_REFERENCE) is proven
  from the live models before page 1 and re-checked periodically (fail closed).
"""
from __future__ import annotations

import argparse
import hashlib
import html
import json
import os
import re
import sys
import time
import traceback
from pathlib import Path

ADAPTER_DIR = Path(__file__).resolve().parent
REPO_ROOT = ADAPTER_DIR.parent.parent
sys.path.insert(0, str(ADAPTER_DIR))

IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".bmp", ".tif", ".tiff", ".webp"}
LEDGER_SCHEMA = "vl18-ledger/1"


# ----------------------------------------------------------------- io helpers
def _sha256_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def _sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _write_atomic(path: Path, text: str) -> None:
    tmp = path.with_name(path.name + ".tmp")
    try:
        with open(tmp, "w", encoding="utf-8", newline="") as fh:
            fh.write(text)
            fh.flush()
            os.fsync(fh.fileno())
        os.replace(tmp, path)
    except BaseException:
        tmp.unlink(missing_ok=True)
        raise


def _write_json_atomic(path: Path, obj) -> None:
    _write_atomic(path, json.dumps(obj, ensure_ascii=False, indent=2))


def select_images(img_dir: Path, max_pages: int | None = None, page_list: Path | None = None) -> list[Path]:
    images = sorted((p for p in img_dir.iterdir() if p.suffix.lower() in IMAGE_EXTENSIONS), key=lambda p: p.name)
    if page_list is not None:
        wanted = [ln.strip() for ln in page_list.read_text(encoding="utf-8").splitlines() if ln.strip()]
        by_name = {p.name: p for p in images}
        missing = [w for w in wanted if w not in by_name]
        if missing:
            raise SystemExit(f"page list references unknown images: {missing[:5]}")
        images = [by_name[w] for w in wanted]
    if max_pages is not None:
        images = images[:max_pages]
    stems = [p.stem for p in images]
    if len(set(stems)) != len(stems):
        raise SystemExit("duplicate image stems in selection")
    return images


def image_manifest(images: list[Path]) -> dict:
    entries = [{"image": p.name, "stem": p.stem, "bytes": p.stat().st_size, "sha256": _sha256_file(p)} for p in images]
    digest = _sha256_bytes("\n".join(f"{e['image']}\t{e['sha256']}" for e in entries).encode())
    return {"pages": len(entries), "tree_sha256": digest, "entries": entries}


# ------------------------------------------------------------ markdown export
_CENTERED_IMAGE_DIV_RE = re.compile(
    r"<div[^>]*style=[\"'][^\"']*text-align:\s*center;?[^\"']*[\"'][^>]*>\s*"
    r"<img\b[^>]*\bsrc=[\"']([^\"']+)[\"'][^>]*>\s*</div>",
    re.IGNORECASE | re.DOTALL,
)
_CENTERED_TEXT_DIV_RE = re.compile(
    r"<div[^>]*style=[\"'][^\"']*text-align:\s*center;?[^\"']*[\"'][^>]*>\s*(.*?)\s*</div>",
    re.IGNORECASE | re.DOTALL,
)
_HTML_TAG_RE = re.compile(r"<[^>]+>")


def result_to_markdown(result) -> str:
    """Official evaluation-oriented export: ``_to_markdown(pretty=False)``.

    Same convention as the VL-1.6 official engine in this repo, so both model
    generations are scored through identical Markdown semantics.
    """
    exported = result._to_markdown(pretty=False)
    md = exported.get("markdown_texts") if isinstance(exported, dict) else exported
    if not isinstance(md, str):
        raise TypeError("PaddleOCRVL result did not expose markdown_texts")
    md = _CENTERED_IMAGE_DIV_RE.sub(lambda m: f"![]({html.unescape(m.group(1))})", md)
    md = _CENTERED_TEXT_DIV_RE.sub(lambda m: html.unescape(_HTML_TAG_RE.sub("", m.group(1)).strip()), md)
    return re.sub(r"\n{3,}", "\n\n", md)


def page_evidence(result) -> dict:
    j = result.json.get("res", result.json) if hasattr(result, "json") else {}
    lay = j.get("layout_det_res", {}) or {}
    blocks = j.get("parsing_res_list", []) or []
    return {
        "layout_boxes": len(lay.get("boxes", []) or []),
        "warp_params": lay.get("warp_params"),
        "labels": [b.get("block_label") for b in blocks],
        "empty_blocks": sum(1 for b in blocks if not (b.get("block_content") or "").strip() and b.get("block_label") not in ("image", "chart", "seal")),
        "model_settings": j.get("model_settings"),
    }


# --------------------------------------------------------------- fingerprint
def _git_head(path: Path) -> str | None:
    head = path / ".git" / "HEAD"
    try:
        ref = head.read_text().strip()
        if ref.startswith("ref:"):
            return (path / ".git" / ref.split(" ", 1)[1]).read_text().strip()
        return ref
    except OSError:
        return None


def run_fingerprint(args, cfg: dict, img_manifest: dict) -> dict:
    import paddleocr
    import paddlex
    import transformers

    try:
        import torch

        torch_v, hip_v = torch.__version__, getattr(torch.version, "hip", None)
    except ImportError:
        torch_v = hip_v = None
    lock = REPO_ROOT / "locks" / "vl18" / "MODEL_LOCK.json"
    fp = {
        "config_sha256": _sha256_bytes(json.dumps(cfg, sort_keys=True).encode()),
        "template": args.template,
        "mode": args.mode,
        "dtype": args.dtype,
        "attn": args.attn,
        "vlm_batch": args.vlm_batch,
        "max_new_tokens": args.max_new_tokens,
        "repetition_penalty": args.repetition_penalty,
        "use_cache": args.use_cache,
        "model_lock_sha256": _sha256_file(lock) if lock.is_file() else None,
        "model_weight_sha256": _sha256_file(Path(args.models_root) / "PaddleOCR-VL-1.8_infer" / "model.safetensors") if args.hash_weights else "skipped",
        "image_tree_sha256": img_manifest["tree_sha256"],
        "paddlex": paddlex.__version__,
        "paddlex_head": _git_head(Path(paddlex.__file__).resolve().parents[1]),
        "paddleocr": paddleocr.__version__,
        "paddleocr_head": _git_head(Path(paddleocr.__file__).resolve().parents[1]),
        "transformers": transformers.__version__,
        "torch": torch_v,
        "hip": hip_v,
        "python": sys.version.split()[0],
    }
    fp["fingerprint"] = _sha256_bytes(json.dumps({k: v for k, v in fp.items() if k != "fingerprint"}, sort_keys=True).encode())
    return fp


# ----------------------------------------------------------------- main loop
def run(args) -> dict:
    import backend_proof
    from pipeline_factory import build_pipeline, render_config

    img_dir, out_dir = Path(args.img_dir), Path(args.out_dir)
    ev_dir = out_dir.parent / f"{out_dir.name}__evidence"
    out_dir.mkdir(parents=True, exist_ok=True)
    ev_dir.mkdir(parents=True, exist_ok=True)
    images = select_images(img_dir, args.max_pages, Path(args.page_list) if args.page_list else None)
    manifest = image_manifest(images)
    knobs = {"VLM_DTYPE": args.dtype, "VLM_ATTN": args.attn, "VLM_BATCH": args.vlm_batch}
    cfg = render_config(args.template, args.models_root, knobs)
    fp = run_fingerprint(args, cfg, manifest)

    ledger_path = ev_dir / "_ledger.json"
    stats_path = out_dir / "_run_stats.json"
    ledger = None
    if ledger_path.is_file():
        ledger = json.loads(ledger_path.read_text(encoding="utf-8"))
        if not args.resume:
            raise SystemExit(f"{out_dir} already has a run ledger; use --resume or a fresh --out-dir")
        if ledger.get("fingerprint", {}).get("fingerprint") != fp["fingerprint"]:
            diff = {k: (ledger.get("fingerprint", {}).get(k), v) for k, v in fp.items() if ledger.get("fingerprint", {}).get(k) != v}
            raise SystemExit(f"resume refused: run fingerprint changed: {diff}")
    elif any(out_dir.glob("*.md")) and not args.resume:
        raise SystemExit(f"{out_dir} contains predictions without a ledger; refusing to mix runs")
    if ledger is None:
        ledger = {"schema": LEDGER_SCHEMA, "fingerprint": fp, "image_manifest": manifest, "pages": {}, "invocations": []}
    _write_json_atomic(ev_dir / "image_manifest.json", manifest)

    t0 = time.perf_counter()
    pipe, _ = build_pipeline(args.template, args.models_root, knobs, device=args.device)
    init_s = time.perf_counter() - t0
    proof = backend_proof.collect(pipe)
    proof["observed_mode"] = backend_proof.classify(proof)
    _write_json_atomic(ev_dir / "backend_proof.json", proof)
    backend_proof.assert_mode(proof, args.mode)
    inv = {"started_at": time.strftime("%Y-%m-%dT%H:%M:%S"), "init_s": init_s, "observed_mode": proof["observed_mode"], "newly_processed": 0, "skipped_existing": 0, "failed": 0, "generation": {"max_new_tokens": args.max_new_tokens, "repetition_penalty": args.repetition_penalty, "use_cache": args.use_cache}}
    ledger["invocations"].append(inv)
    print(f"[vl18] mode={proof['observed_mode']} pages={len(images)} init={init_s:.1f}s fingerprint={fp['fingerprint'][:12]}", flush=True)

    predict_kw = {}
    if args.max_new_tokens:
        predict_kw["max_new_tokens"] = args.max_new_tokens
    if args.repetition_penalty is not None:
        predict_kw["repetition_penalty"] = args.repetition_penalty
    if args.use_cache:
        predict_kw["vlm_extra_args"] = {"use_cache": True}
    for idx, img in enumerate(images):
        md_path = out_dir / f"{img.stem}.md"
        prev = ledger["pages"].get(img.name)
        if args.resume and prev and prev.get("status") in ("PASS", "EMPTY_UNVALIDATED") and md_path.is_file() and _sha256_file(md_path) == prev.get("md_sha256"):
            inv["skipped_existing"] += 1
            continue
        attempts, rec = 0, None
        while attempts <= args.retries:
            attempts += 1
            start = time.perf_counter()
            try:
                results = pipe.predict(str(img), **predict_kw)
                if len(results) != 1:
                    raise RuntimeError(f"expected 1 page result, got {len(results)}")
                md = result_to_markdown(results[0])
                dt = time.perf_counter() - start
                _write_atomic(md_path, md)
                status = "PASS" if md.strip() else "EMPTY_UNVALIDATED"
                if args.page_timeout and dt > args.page_timeout:
                    status = "TIMEOUT"
                rec = {"status": status, "seconds": round(dt, 3), "attempts": attempts, "md_sha256": _sha256_file(md_path), "md_chars": len(md), **page_evidence(results[0])}
                if status == "TIMEOUT":
                    md_path.unlink(missing_ok=True)
                    rec["md_sha256"] = None
                break
            except Exception as exc:  # noqa: BLE001 - per-page failure is recorded, run continues
                rec = {"status": "FAILED", "seconds": round(time.perf_counter() - start, 3), "attempts": attempts, "error": repr(exc)[:2000], "traceback": traceback.format_exc()[-8000:]}
                md_path.unlink(missing_ok=True)
                with open(ev_dir / "_errors.log", "a", encoding="utf-8") as fh:
                    fh.write(f"[{time.strftime('%Y-%m-%dT%H:%M:%S')}] {img.name} attempt {attempts}: {exc!r}\n{rec['traceback']}\n")
        rec["image_sha256"] = manifest["entries"][idx]["sha256"]
        rec["finished_at"] = time.strftime("%Y-%m-%dT%H:%M:%S")
        ledger["pages"][img.name] = rec
        inv["newly_processed"] += 1
        inv["failed"] += rec["status"] in ("FAILED", "TIMEOUT")
        (ev_dir / "pages").mkdir(exist_ok=True)
        _write_json_atomic(ev_dir / "pages" / f"{img.stem}.json", rec)
        if args.proof_every and (idx + 1) % args.proof_every == 0:
            again = backend_proof.collect(pipe)
            backend_proof.assert_mode(again, args.mode)
        inv["ended_at"] = time.strftime("%Y-%m-%dT%H:%M:%S")
        _write_json_atomic(ledger_path, ledger)
        _write_json_atomic(stats_path, _contract_stats(ledger, images))
        print(f"[vl18] {idx + 1}/{len(images)} {img.name} {rec['status']} {rec['seconds']:.1f}s", flush=True)

    stats = _contract_stats(ledger, images)
    _write_json_atomic(stats_path, stats)
    _write_json_atomic(ledger_path, ledger)
    return {k: stats[k] for k in ("selected_pages", "ok", "fail", "newly_processed", "skipped_existing")}


def _contract_stats(ledger: dict, images: list[Path]) -> dict:
    """Schema-v2 ``_run_stats.json`` for scripts/verify_prediction_set.py."""
    pages, failed = {}, []
    for p in images:
        rec = ledger["pages"].get(p.name)
        st = rec["status"] if rec else "NOT_RUN"
        ok = st in ("PASS", "EMPTY_UNVALIDATED")
        pages[p.name] = {"status": "ok" if ok else f"failed: {st}", "vl18_status": st, "seconds": rec.get("seconds") if rec else None, "source": "fresh"}
        if not ok:
            failed.append(p.name)
    inv = ledger["invocations"][-1] if ledger["invocations"] else {}
    return {
        "schema_version": 2,
        "engine": "paddleocr-vl-1.8-official",
        "selected_pages": len(images),
        "count": len(images),
        "ok": len(images) - len(failed),
        "fail": len(failed),
        "newly_processed": inv.get("newly_processed", 0),
        "skipped_existing": inv.get("skipped_existing", 0),
        "pages": pages,
        "failed_pages": failed,
        "invocations": ledger["invocations"],
        "fingerprint": ledger["fingerprint"]["fingerprint"],
    }


def run_adapter(img_dir, out_dir, server_url: str = "", **overrides) -> dict:
    """Template-contract entry point; ``server_url`` is unused (in-process engine)."""
    del server_url
    argv = ["--img-dir", str(img_dir), "--out-dir", str(out_dir)]
    for k, v in overrides.items():
        argv += [f"--{k.replace('_', '-')}", str(v)]
    return run(build_parser().parse_args(argv))


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--img-dir", required=True)
    p.add_argument("--out-dir", required=True)
    p.add_argument("--models-root", default=os.environ.get("VL18_MODELS_ROOT", str(REPO_ROOT / "models" / "vl18")))
    p.add_argument("--template", default="PaddleOCR-VL-1.8.gpu_hybrid.yaml")
    p.add_argument("--mode", default="GPU_HYBRID", choices=["GPU_FULL_CORE", "GPU_HYBRID", "CPU_REFERENCE"])
    p.add_argument("--device", default="cpu", help="pipeline default device; sub-modules may pin their own")
    p.add_argument("--dtype", default="bfloat16")
    p.add_argument("--attn", default="sdpa")
    p.add_argument("--vlm-batch", type=int, default=-1)
    p.add_argument("--max-new-tokens", type=int, default=0, help="0 = official pipeline default")
    p.add_argument("--repetition-penalty", type=float, default=None, help="HF generate repetition_penalty (None = pipeline default)")
    p.add_argument("--use-cache", action="store_true", help="force HF generate use_cache=True (default follows model generation_config)")
    p.add_argument("--max-pages", type=int, default=None)
    p.add_argument("--page-list", default=None, help="file with one image name per line (fixed subsets)")
    p.add_argument("--retries", type=int, default=1)
    p.add_argument("--page-timeout", type=float, default=0.0, help="seconds; 0 disables TIMEOUT classification")
    p.add_argument("--proof-every", type=int, default=50)
    p.add_argument("--resume", action="store_true")
    p.add_argument("--hash-weights", action="store_true")
    return p


if __name__ == "__main__":
    print(json.dumps(run(build_parser().parse_args()), indent=2))
