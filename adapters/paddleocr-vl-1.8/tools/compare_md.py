"""Compare two Markdown prediction files/dirs: exact match ratio and difflib similarity."""
import difflib
import sys
from pathlib import Path


def load(p: Path) -> dict:
    if p.is_file():
        return {p.name: p.read_text(encoding="utf-8")}
    return {f.relative_to(p).as_posix(): f.read_text(encoding="utf-8") for f in sorted(p.rglob("*.md"))}


a, b = load(Path(sys.argv[1])), load(Path(sys.argv[2]))
common = sorted(set(a) & set(b))
exact = sum(a[k] == b[k] for k in common)
sims = [difflib.SequenceMatcher(None, a[k], b[k], autojunk=False).ratio() for k in common]
print(f"files A={len(a)} B={len(b)} common={len(common)} exact={exact} mean_sim={sum(sims)/max(len(sims),1):.4f} min_sim={min(sims) if sims else 0:.4f}")
for k, s in sorted(zip(common, sims), key=lambda t: t[1])[:5]:
    print(f"  {s:.4f} {k}")
