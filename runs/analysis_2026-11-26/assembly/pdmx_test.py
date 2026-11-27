"""A second kind of music for the assembly test bed (2026-11-26): spec 4's two-voice render set (unseen PDMX scores), its labels turned into MusicXML
(seq_predict.delinearize, the page assembly's own), drawn by Verovio with every note's x (render_x.py's way). Writes pdmx/<n>.musicxml and
pdmx_x.jsonl, and pdmx_names.txt. usage: pdmx_test.py"""
import json, random, sys
import xml.etree.ElementTree as ET
from pathlib import Path
import verovio
ROOT = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(ROOT / "train"), str(ROOT / "eval")]
from build_seq_dataset import render_system  # noqa: E402
from seq_predict import delinearize  # noqa: E402
SET = ROOT / "data/cause_sets/held_out_2026-11-19c/two_voices/clean"
HERE = Path(__file__).resolve().parent
tk = verovio.toolkit(); names = []
with open(HERE / "pdmx_x.jsonl", "w") as out:
    for k, name in enumerate((SET / "samples.dev.txt").read_text().split()):
        try:
            xml = delinearize((SET / f"{name}.lmx").read_text())
            part = ET.fromstring(xml.encode()).find("part")
            if part is None or not part.findall("measure"):
                continue
            got = render_system(tk, xml, random.Random(k), label_part=part)
        except Exception:
            continue
        if got is None:
            continue
        stem = name.replace("/", "_")
        (HERE / "pdmx" / f"{stem}.musicxml").write_text(xml)
        out.write(json.dumps({"name": stem, "x": got[2]}) + "\n"); names.append(stem)
(HERE / "pdmx_names.txt").write_text("\n".join(names) + "\n")
print(len(names), "systems")
