"""render_x.py in parallel, for OLiMPiC's training systems (the grouping model's data): each system drawn by Verovio as training crops are,
every note's and rest's x in the crop (seq.note_x.head_x). usage: render_many.py NAMES OUT.jsonl [--workers N]"""
import json, multiprocessing as mp, random, sys
import xml.etree.ElementTree as ET
from pathlib import Path
ROOT = Path(__file__).resolve().parents[3]
SOURCE = ROOT / "data/raw/olimpic/olimpic-1.0-synthetic"
SEED_OFFSET = int(__import__("os").environ.get("SEED_OFFSET", "0"))  # another engraving draw of the same systems


def work(job):
    k, name = job
    sys.path.insert(0, str(ROOT / "train"))
    import verovio
    from build_seq_dataset import render_system
    global TK
    if "TK" not in globals():
        TK = verovio.toolkit()
    try:
        text = (SOURCE / f"{name}.musicxml").read_text()
        got = render_system(TK, text, random.Random(k + SEED_OFFSET), label_part=ET.fromstring(text.encode()).find("part"))
    except Exception:
        got = None
    return {"name": name, "x": None if got is None else got[2]}


if __name__ == "__main__":
    names = Path(sys.argv[1]).read_text().split()
    workers = int(sys.argv[sys.argv.index("--workers") + 1]) if "--workers" in sys.argv else 24
    with mp.get_context("spawn").Pool(workers) as pool, open(sys.argv[2], "x") as out:
        for n, row in enumerate(pool.imap(work, enumerate(names), chunksize=8)):
            out.write(json.dumps(row) + "\n")
            if n % 1000 == 0:
                print(n, flush=True)
    print("DONE")
