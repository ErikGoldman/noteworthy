"""What OMR-NED charges, by kind of edit (2026-11-27; SEGMENTER.md): for each page of PRED against GOLD, the authors' comparison as
eval/omr_ned.py runs it with Voicing (compare_parsed's parse and annotation, its options' defaults), each edit operation's cost summed by
its name (musicdiff's: insertnote, editpitch, editnoteduration, editaccidental, editarticulation, ...), over all pages and as a share of
the total. Runs in .venv-musicdiff. usage: ned_costs.py PRED_DIR GOLD_DIR [--limit N] [--jobs N]"""
from __future__ import annotations

import multiprocessing as mp
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "eval"))


SLUR_REFUND = "slur timing refunded (slurs charged by note, omr_ned's default)"


def kind_of(operation) -> str:
    """The edit's name, and for an extra (a mark beside the notes: dynamic, wedge, articulation, ...) also what kind of extra it is."""
    name = operation[0]
    if name.startswith("extra"):
        thing = operation[2] if operation[2] is not None else operation[1]
        return f"{name}: {str(thing).split(',')[0]}"
    return name


def page_costs(job) -> tuple[str, dict, int]:
    pred, gold = job
    try:
        import omr_ned as N
        metric = N.authors_metric()
        options = N.Options()
        gold_score = N.parsed_as_authors_do(metric, gold, prediction=False)
        pred_score = N.parsed_as_authors_do(metric, pred, prediction=True)
        pred_ann, gold_ann = metric.AnnScore(pred_score, options.detail()), metric.AnnScore(gold_score, options.detail())
        operations, _ = metric.Comparison.annotated_scores_diff(pred_ann, gold_ann)
        costs = Counter()
        for operation in operations:
            if operation[0] != "notepair":  # the alignment's free record of the notes it lined up
                costs[kind_of(operation)] += next(x for x in reversed(operation) if isinstance(x, int))  # a tie's or slur's edit ends in its positions
        refunds = N.slur_timing_refunds(operations, pred_ann, gold_ann, pred_score, gold_score, metric.Comparison)
        costs[SLUR_REFUND] -= sum(refunds.values())
        return gold.stem, dict(costs), pred_ann.notation_size() + gold_ann.notation_size()
    except Exception as e:  # noqa: BLE001  a page the authors' code cannot compare is reported, not charged
        return gold.stem, {"failed: " + type(e).__name__: 1}, 0


def main():
    pred_dir, gold_dir = Path(sys.argv[1]), Path(sys.argv[2])
    limit = int(sys.argv[sys.argv.index("--limit") + 1]) if "--limit" in sys.argv else None
    jobs = int(sys.argv[sys.argv.index("--jobs") + 1]) if "--jobs" in sys.argv else 16
    pages = sorted(gold_dir.glob("*.musicxml"))[:limit]
    total, size = Counter(), 0
    with mp.get_context("spawn").Pool(jobs) as pool:
        for _, costs, n in pool.imap_unordered(page_costs, [(pred_dir / p.name, p) for p in pages]):
            total.update(costs); size += n
    edits = sum(v for k, v in total.items() if not k.startswith("failed"))
    print(f"{len(pages)} pages; edit cost {edits} over a notation size of {size} (OMR-NED of the pooled pages {100 * edits / max(size, 1):.2f})")
    for name, cost in total.most_common():
        print(f"  {cost:8}  {100 * cost / max(edits, 1):5.1f}%  {name}")


if __name__ == "__main__":
    main()
