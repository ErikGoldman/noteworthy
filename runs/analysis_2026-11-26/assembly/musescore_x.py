"""MuseScore's layout of each OLiMPiC dev system as positions in the system (2026-11-26, a second engraver for the grouping model): every
<note>'s x = (the widths of the measures before it + its default-x) / the system's total width, in document order as seq.note_x.head_x gives
them; None where MuseScore gives no default-x (rests). usage: musescore_x.py NAMES OUT.jsonl"""
import json, sys
import xml.etree.ElementTree as ET
from pathlib import Path
SOURCE = Path("/home/erikg/projects/noteworthy/data/raw/olimpic/olimpic-1.0-synthetic")
with open(sys.argv[2], "x") as out:
    for name in Path(sys.argv[1]).read_text().split():
        part = ET.parse(SOURCE / f"{name}.musicxml").getroot().find("part")
        measures = part.findall("measure")
        widths = [float(m.get("width", "nan")) for m in measures]
        total = sum(widths)
        xs, before = [], 0.0
        for m, w in zip(measures, widths):
            for note in m.iter("note"):
                dx = note.get("default-x")
                xs.append(None if dx is None or total != total else round((before + float(dx)) / total, 5))
            before += w
        out.write(json.dumps({"name": name, "x": xs}) + "\n")
