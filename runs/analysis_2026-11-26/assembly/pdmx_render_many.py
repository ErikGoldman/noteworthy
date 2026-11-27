"""PDMX training systems for the grouping model (2026-11-26): each label turned into MusicXML (seq_predict.delinearize) and drawn by Verovio with every
note's x, in parallel. Writes OUT_DIR/<n>.musicxml and OUT.jsonl. usage: pdmx_render_many.py ROOT NAMES_LIMIT OUT_DIR OUT.jsonl"""
import json, multiprocessing as mp, random, sys
import xml.etree.ElementTree as ET
from pathlib import Path
ROOT = Path(__file__).resolve().parents[3]


def work(job):
    k, root, name, out_dir = job
    sys.path[:0] = [str(ROOT / "train"), str(ROOT / "eval")]
    import verovio
    from build_seq_dataset import render_system
    from seq_predict import delinearize
    global TK
    if "TK" not in globals():
        TK = verovio.toolkit()
    try:
        xml = delinearize((Path(root) / f"{name}.lmx").read_text())
        part = ET.fromstring(xml.encode()).find("part")
        if part is None or not part.findall("measure"):
            return None
        got = render_system(TK, xml, random.Random(k), label_part=part)
    except Exception:
        return None
    if got is None:
        return None
    stem = name.replace("/", "_")
    (Path(out_dir) / f"{stem}.musicxml").write_text(xml)
    return {"name": stem, "x": got[2]}


if __name__ == "__main__":
    root, limit, out_dir, out = sys.argv[1], int(sys.argv[2]), sys.argv[3], sys.argv[4]
    names = (Path(root) / "samples.train.txt").read_text().split()
    random.Random(0).shuffle(names)
    jobs = [(k, root, n, out_dir) for k, n in enumerate(names[:limit])]
    with mp.get_context("spawn").Pool(24) as pool, open(out, "x") as f:
        kept = 0
        for row in pool.imap(work, jobs, chunksize=8):
            if row:
                f.write(json.dumps(row) + "\n"); kept += 1
    Path(out).with_suffix(".names.txt").write_text("".join(json.loads(l)["name"] + "\n" for l in open(out)))
    print(kept, "systems")
