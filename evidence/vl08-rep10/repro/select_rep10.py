"""Deterministic pre-registered 10-page representative selection for VL-1.8 VL08 smoke.

Run BEFORE inference. Writes page list, GT subset, rationale and sha256 digests
into outputs/vl18/VL08-rep10/selection/ plus the GT subset manifest under
eval-infra/01-omnidocbench/data/.

Selection rule (fixed, reproducible; salt = VL08-rep10/v1):
  rank(page) = sha256(salt + "|" + image_stem) hex ascending (tiebreak stem)
  Excluded stems: pages measured pathologically slow in prior audit evidence.
  Substantive guard: content_chars >= 200 and layout_dets >= 8 for hard strata;
                     content_chars >= 500 and layout_dets >= 8 for v1.5 strata.
  content_chars = total chars of non-ignored layout_dets text/html/latex/content.

  Stratum equation_hard: 2 pages
    A1 = min(rank) over eligible subset==equation_hard
    A2 = min(rank) with data_source != A1.data_source
  Stratum table_hard: 2 pages (same B1/B2 rule)
  Stratum layout_hard: 2 pages (same C1/C2 rule)
  Stratum v1.5: 4 pages, one per coverage cell in fixed order:
    D1 language=en_ch_mixed, layout in {double_column,three_column,1andmore_column}
    D2 language=simplified_chinese, layout in {double_column,three_column,1andmore_column}
    D3 language=english, layout in {double_column,three_column,1andmore_column}
    D4 layout=other_layout, language in {simplified_chinese,english},
       data_source in {newspaper,magazine,research_report,note}
    Each cell takes min(rank) among eligible pages not already selected.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

REPO_ROOT = Path(r"C:\Users\AMD\Desktop\paddleocr\omnidocbench-amd-windows")
DATA = REPO_ROOT / "eval-infra" / "01-omnidocbench" / "data"
MANIFEST = DATA / "OmniDocBench.json"
GT_SUBSET = DATA / "OmniDocBench_vl18_smoke_rep10.json"
OUT = REPO_ROOT / "outputs" / "vl18" / "VL08-rep10" / "selection"

SALT = "VL08-rep10/v1"
EXCLUDED_STEMS = {
    # prior audit (tmp/audit-vl18/diverse4, 2026-12-03): >9 min with no result,
    # historical_document layout_hard page; excluded from a 10-page smoke budget.
    "page-dad79c54-8125-4927-9988-ee1d2a139d7b",
}
MULTI_COL = {"double_column", "three_column", "1andmore_column"}
# Substantive-page guards (pre-registered): every page must carry enough GT
# content that each of the four metrics has a non-trivial sample on that page.
HARD_MIN_CHARS, HARD_MIN_DETS = 200, 8
V15_MIN_CHARS, V15_MIN_DETS = 500, 8


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def rank_key(stem: str) -> str:
    return hashlib.sha256(f"{SALT}|{stem}".encode("utf-8")).hexdigest()


def attr(page: dict, key: str):
    return page.get("page_info", {}).get("page_attribute", {}).get(key)


def stem_of(page: dict) -> str:
    return Path(page["page_info"]["image_path"]).stem


def content_chars(page: dict) -> int:
    total = 0
    for det in page.get("layout_dets") or []:
        if det.get("ignore"):
            continue
        for field in ("text", "html", "latex", "content"):
            total += len(str(det.get(field) or ""))
    return total


def n_regions(page: dict, categories: set[str]) -> int:
    return sum(1 for det in page.get("layout_dets") or [] if det.get("category_type") in categories)


def substantive(page: dict, min_chars: int, min_dets: int) -> bool:
    return content_chars(page) >= min_chars and len(page.get("layout_dets") or []) >= min_dets


def select_one(pool, selected_stems, stratum, slot, predicate):
    ranked = sorted(
        (p for p in pool if stem_of(p) not in selected_stems and predicate(p)),
        key=lambda p: (rank_key(stem_of(p)), stem_of(p)),
    )
    if not ranked:
        raise SystemExit(f"empty candidate pool for {stratum}/{slot}")
    return ranked[0]


def main() -> int:
    pages = json.loads(MANIFEST.read_text(encoding="utf-8"))
    by_subset = {}
    for pg in pages:
        if stem_of(pg) in EXCLUDED_STEMS:
            continue
        by_subset.setdefault(attr(pg, "subset"), []).append(pg)

    picked = []  # (stratum, slot, page, guard_description)

    hard_guard = lambda p: substantive(p, HARD_MIN_CHARS, HARD_MIN_DETS)  # noqa: E731

    eq = by_subset.get("equation_hard", [])
    a1 = select_one(eq, set(), "equation_hard", "A1", hard_guard)
    a2 = select_one(eq, {stem_of(a1)}, "equation_hard", "A2", lambda p, a1=a1: hard_guard(p) and attr(p, "data_source") != attr(a1, "data_source"))
    picked += [("equation_hard", "A1", a1), ("equation_hard", "A2", a2)]

    tb = by_subset.get("table_hard", [])
    b1 = select_one(tb, set(), "table_hard", "B1", hard_guard)
    b2 = select_one(tb, {stem_of(b1)}, "table_hard", "B2", lambda p, b1=b1: hard_guard(p) and attr(p, "data_source") != attr(b1, "data_source"))
    picked += [("table_hard", "B1", b1), ("table_hard", "B2", b2)]

    lh = by_subset.get("layout_hard", [])
    c1 = select_one(lh, set(), "layout_hard", "C1", hard_guard)
    c2 = select_one(lh, {stem_of(c1)}, "layout_hard", "C2", lambda p, c1=c1: hard_guard(p) and attr(p, "data_source") != attr(c1, "data_source"))
    picked += [("layout_hard", "C1", c1), ("layout_hard", "C2", c2)]

    v15_guard = lambda p: substantive(p, V15_MIN_CHARS, V15_MIN_DETS)  # noqa: E731
    v15 = by_subset.get("v1.5", [])
    chosen = {stem_of(p) for _, _, p in picked}
    d1 = select_one(v15, chosen, "v1.5", "D1", lambda p: v15_guard(p) and attr(p, "language") == "en_ch_mixed" and attr(p, "layout") in MULTI_COL)
    chosen.add(stem_of(d1))
    d2 = select_one(v15, chosen, "v1.5", "D2", lambda p: v15_guard(p) and attr(p, "language") == "simplified_chinese" and attr(p, "layout") in MULTI_COL)
    chosen.add(stem_of(d2))
    d3 = select_one(v15, chosen, "v1.5", "D3", lambda p: v15_guard(p) and attr(p, "language") == "english" and attr(p, "layout") in MULTI_COL)
    chosen.add(stem_of(d3))
    d4 = select_one(
        v15,
        chosen,
        "v1.5",
        "D4",
        lambda p: v15_guard(p)
        and attr(p, "layout") == "other_layout"
        and attr(p, "language") in {"simplified_chinese", "english"}
        and attr(p, "data_source") in {"newspaper", "magazine", "research_report", "note"},
    )
    picked += [("v1.5", "D1", d1), ("v1.5", "D2", d2), ("v1.5", "D3", d3), ("v1.5", "D4", d4)]

    entries = []
    images_dir = DATA / "images"
    for order, (stratum, slot, page) in enumerate(picked, 1):
        image = page["page_info"]["image_path"]
        stem = Path(image).stem
        image_file = images_dir / image
        if not image_file.is_file():
            raise SystemExit(f"selected image missing: {image_file}")
        entries.append(
            {
                "order": order,
                "stratum": stratum,
                "slot": slot,
                "rank_sha256": rank_key(stem),
                "image": image,
                "stem": stem,
                "bytes": image_file.stat().st_size,
                "sha256": sha256_file(image_file),
                "data_source": attr(page, "data_source"),
                "language": attr(page, "language"),
                "layout": attr(page, "layout"),
                "special_issue": attr(page, "special_issue"),
                "subset": attr(page, "subset"),
                "layout_dets": len(page.get("layout_dets") or []),
                "gt_content_chars": content_chars(page),
                "gt_table_regions": n_regions(page, {"table"}),
                "gt_formula_regions": n_regions(page, {"equation_isolated", "equation_semantic"}),
            }
        )

    # --- fixed coverage/representativeness checks (fail closed) -----------
    subset_counts = {}
    for e in entries:
        subset_counts[e["subset"]] = subset_counts.get(e["subset"], 0) + 1
    langs = {e["language"] for e in entries if e["subset"] == "v1.5"}
    multi_col = sum(1 for e in entries if e["layout"] in MULTI_COL)
    sources = {e["data_source"] for e in entries}
    table_gt = sum(e["gt_table_regions"] for e in entries)
    formula_gt = sum(e["gt_formula_regions"] for e in entries)
    checks = {
        "pages_are_10": len(entries) == 10,
        "unique_stems": len({e["stem"] for e in entries}) == 10,
        "equation_hard_2": subset_counts.get("equation_hard") == 2,
        "table_hard_2": subset_counts.get("table_hard") == 2,
        "layout_hard_2": subset_counts.get("layout_hard") == 2,
        "v1_5_4": subset_counts.get("v1.5") == 4,
        "v1_5_covers_zh_mixed_en": {"simplified_chinese", "en_ch_mixed", "english"} <= langs,
        "multi_column_pages_ge_3": multi_col >= 3,
        "distinct_data_sources_ge_6": len(sources) >= 6,
        "gt_table_regions_ge_2": table_gt >= 2,
        "gt_formula_regions_ge_10": formula_gt >= 10,
        "all_pages_substantive": all(e["layout_dets"] >= HARD_MIN_DETS for e in entries)
        and all(e["gt_content_chars"] >= (V15_MIN_CHARS if e["subset"] == "v1.5" else HARD_MIN_CHARS) for e in entries),
    }
    if not all(checks.values()):
        raise SystemExit(f"selection coverage checks failed: {checks}")

    coverage = {
        "subset_counts": subset_counts,
        "languages": sorted({e["language"] for e in entries}),
        "layouts": sorted({e["layout"] for e in entries}),
        "data_sources": sorted(sources),
        "multi_column_pages": multi_col,
        "gt_table_regions_total": table_gt,
        "gt_formula_regions_total": formula_gt,
    }

    OUT.mkdir(parents=True, exist_ok=True)

    pages_txt = OUT / "pages.txt"
    pages_txt.write_text("".join(e["image"] + "\n" for e in entries), encoding="utf-8", newline="")

    gt_subset = [page for _, _, page in picked]
    GT_SUBSET.write_text(json.dumps(gt_subset, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="")

    selection = {
        "schema": "vl18-rep10-selection/1",
        "purpose": "VL08 fixed representative 10-page smoke selection (OmniDocBench v1.6)",
        "created_before_inference": True,
        "salt": SALT,
        "rank_rule": "sha256(SALT + '|' + image_stem), hex ascending; per-cell min, tiebreak stem",
        "excluded_stems": sorted(EXCLUDED_STEMS),
        "exclusion_reason": "page-dad79c54-8125-4927-9988-ee1d2a139d7b exceeded 9 minutes with no result in prior audit run tmp/audit-vl18/diverse4 (2026-12-03); a 10-page fixed-run budget excludes measured-pathological pages. No other exclusions.",
        "substantive_guard": {
            "hard_min_content_chars": HARD_MIN_CHARS,
            "hard_min_layout_dets": HARD_MIN_DETS,
            "v1_5_min_content_chars": V15_MIN_CHARS,
            "v1_5_min_layout_dets": V15_MIN_DETS,
            "content_chars_definition": "sum of non-ignored layout_dets text/html/latex/content lengths",
        },
        "manifest_path": "eval-infra/01-omnidocbench/data/OmniDocBench.json",
        "manifest_sha256": sha256_file(MANIFEST),
        "gt_subset_path": "eval-infra/01-omnidocbench/data/OmniDocBench_vl18_smoke_rep10.json",
        "gt_subset_sha256": sha256_file(GT_SUBSET),
        "coverage": coverage,
        "checks": checks,
        "pages": entries,
        "artifacts_sha256": {
            "pages.txt": sha256_file(pages_txt),
            "rationale.md": None,  # filled below
        },
    }
    rationale = render_rationale(selection)
    rat_path = OUT / "rationale.md"
    rat_path.write_text(rationale, encoding="utf-8", newline="")
    selection["artifacts_sha256"]["rationale.md"] = sha256_file(rat_path)

    sel_path = OUT / "selection.json"
    sel_path.write_text(json.dumps(selection, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="")

    sums = [
        f"{sha256_file(pages_txt)}  pages.txt",
        f"{sha256_file(sel_path)}  selection.json",
        f"{sha256_file(rat_path)}  rationale.md",
        f"{sha256_file(GT_SUBSET)}  eval-infra/01-omnidocbench/data/OmniDocBench_vl18_smoke_rep10.json",
        f"{sha256_file(MANIFEST)}  eval-infra/01-omnidocbench/data/OmniDocBench.json",
    ]
    for e in entries:
        sums.append(f"{e['sha256']}  image:{e['image']}")
    (OUT / "sha256sums.txt").write_text("\n".join(sums) + "\n", encoding="utf-8", newline="")

    print(
        json.dumps(
            {
                "pages": [e["image"] for e in entries],
                "coverage": coverage,
                "checks": checks,
                "gt_subset": str(GT_SUBSET),
                "gt_subset_sha256": sha256_file(GT_SUBSET),
                "selection_sha256": {
                    "pages.txt": sha256_file(pages_txt),
                    "selection.json": sha256_file(sel_path),
                    "rationale.md": sha256_file(rat_path),
                    "sha256sums.txt": sha256_file(OUT / "sha256sums.txt"),
                },
            },
            ensure_ascii=False,
            indent=2,
        )
    )
    return 0


def render_rationale(selection: dict) -> str:
    lines = [
        "# VL08 固定+代表性 10 页选择说明（推理前预注册）",
        "",
        "本目录下的 pages.txt / selection.json / rationale.md / sha256sums.txt 均在推理开始前生成；",
        "页面集完全由下述固定规则决定，未参考任何模型预测或分数。",
        "",
        "## 规则",
        "",
        f"- 固定盐值：{selection['salt']}",
        f"- 排序键：{selection['rank_rule']}",
        "- 分层配额：equation_hard 2 页、table_hard 2 页、layout_hard 2 页、v1.5 4 页（覆盖简中/中英混/英文 + 多栏/复杂版式）",
        "- 硬子集内两页要求 data_source 不同；v1.5 的 4 页按固定覆盖单元 D1-D4 各取 1 页",
        "- 实质内容门（预注册）：硬子集页 GT 内容 >= 200 字符且布局框 >= 8；v1.5 页 GT 内容 >= 500 字符且布局框 >= 8，保证每页对四项指标都有非平凡样本",
        "- 排除页：仅排除先前审计中实测 >9 分钟无结果的病态页（见 selection.json exclusion_reason）",
        "",
        "## 逐页",
        "",
        "| # | 层 | 位置 | 图像 | subset | language | layout | data_source | 框数 | GT字符 | 表区 | 公式区 | rank sha256(前12) |",
        "|---|---|---|---|---|---|---|---|---|---|---|---|---|",
    ]
    for e in selection["pages"]:
        lines.append(
            f"| {e['order']} | {e['stratum']} | {e['slot']} | {e['image']} | {e['subset']} | {e['language']} | {e['layout']} | {e['data_source']} | {e['layout_dets']} | {e['gt_content_chars']} | {e['gt_table_regions']} | {e['gt_formula_regions']} | {e['rank_sha256'][:12]} |"
        )
    cov = selection["coverage"]
    lines += [
        "",
        "## 覆盖检查",
        "",
        f"- subset 计数：{json.dumps(cov['subset_counts'], ensure_ascii=False)}",
        f"- 语言：{', '.join(cov['languages'])}",
        f"- 版式：{', '.join(cov['layouts'])}（多栏页 {cov['multi_column_pages']} 页）",
        f"- 数据来源（{len(cov['data_sources'])} 种）：{', '.join(cov['data_sources'])}",
        f"- GT 表区总数：{cov['gt_table_regions_total']}；GT 公式区总数：{cov['gt_formula_regions_total']}",
        "",
        "## 设计意图",
        "",
        "- 2 页 equation_hard 保证 display_formula 有 GT 样本 -> Formula CDM 可评（并非全为 0）。",
        "- 2 页 table_hard 保证 table 有 GT 样本 -> Table TEDS 可评。",
        "- 2 页 layout_hard 覆盖复杂/缺陷版式 -> 阅读顺序与文本鲁棒性。",
        "- 4 页 v1.5 覆盖简中、中英混、英文、多栏与复杂版式，避免旧 smoke 只含 PPT 英文单栏的偏差。",
        "- 选择基于 sha256 排序而非人工挑页，任何人可按 salt 重算得到同一页集。",
        "",
        "## 完整性",
        "",
        f"- pages.txt sha256：{selection['artifacts_sha256']['pages.txt']}",
        f"- rationale.md sha256：{selection['artifacts_sha256']['rationale.md']}",
        f"- GT 子集 OmniDocBench_vl18_smoke_rep10.json sha256：{selection['gt_subset_sha256']}",
        f"- 全量 manifest sha256：{selection['manifest_sha256']}",
        "- 每页图像 sha256 见 sha256sums.txt 与 selection.json.pages[].sha256。",
        "",
    ]
    return "\n".join(lines)


if __name__ == "__main__":
    raise SystemExit(main())
