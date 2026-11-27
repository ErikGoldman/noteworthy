"""Each OLiMPiC dev system drawn by Verovio as the training crops are (build_seq_dataset.render_system), with every note's and rest's x in the
crop as a share of its width (seq.note_x.head_x), for the assembly test bed. usage: render_x.py NAMES OUT.jsonl"""
import json, random, sys
import xml.etree.ElementTree as ET
from pathlib import Path
import verovio
ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "train"))
import seq.note_x as NX  # noqa: E402
from build_seq_dataset import render_system  # noqa: E402
from lxml import etree  # noqa: E402


def notehead_x(svg: bytes) -> dict[str, float]:
    """As seq.note_x.page_x, but a note's x is its notehead glyph's (not its first glyph's, which may be an accidental or a dot), and a
    rest's its own glyph's: so that what sounds together lines up."""
    root = etree.fromstring(svg)
    inner = root.find(f"{NX.SVG}svg")
    vb = [float(v) for v in inner.get("viewBox").split()]
    px_per_unit = float(root.get("width").removesuffix("px")) / vb[2]
    margin = next((g for g in inner.iter(f"{NX.SVG}g") if "page-margin" in (g.get("class") or "")), None)
    offset = float(NX.TRANSLATE.search(margin.get("transform")).group(1)) if margin is not None and margin.get("transform") else 0.0
    out = {}
    for g in inner.iter(f"{NX.SVG}g"):
        kind = (g.get("class") or "").split()[:1]
        if kind not in (["note"], ["rest"]):
            continue
        head = next((h for h in g.iter(f"{NX.SVG}g") if "notehead" in (h.get("class") or "").split()), g) if kind == ["note"] else g
        use = next(head.iter(f"{NX.SVG}use"), None)
        if use is None:
            continue
        found = NX.TRANSLATE.search(use.get("transform") or "")
        x = float(found.group(1)) if found else use.get("x")
        if x is not None:
            out[g.get("id")] = (float(x) + offset - vb[0]) * px_per_unit
    return out


NX.page_x = notehead_x
SOURCE = ROOT / "data/raw/olimpic/olimpic-1.0-synthetic"
tk = verovio.toolkit()
with open(sys.argv[2], "x") as out:
    for k, name in enumerate(Path(sys.argv[1]).read_text().split()):
        text = (SOURCE / f"{name}.musicxml").read_text()
        part = ET.fromstring(text.encode()).find("part")
        try:
            got = render_system(tk, text, random.Random(k), label_part=part)
        except Exception:
            got = None
        out.write(json.dumps({"name": name, "x": None if got is None else got[2]}) + "\n")
