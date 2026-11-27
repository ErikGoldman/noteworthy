"""Pixel targets for a symbol detector, drawn from the same SVG as the training crop (2026-11-26; MULTI_VOICE.md, phase 1).

Every drawn element of Verovio's SVG belongs to the nearest group that carries a class (a notehead's glyph to its `notehead`, a beam's polygon
to its `beam`, not to the `chord` or `measure` around it), and each such class falls in one channel. A channel's mask is its elements alone,
rasterized as the crop is and cut to the crop. Noteheads and rests are also instances: each filled with its own colour in one raster (colours
whose red is 0, so that a colour blended with the white page at a glyph's edge never matches another instance), so that the heads of a chord of
seconds stay apart, each with the id of the note or rest it draws (Verovio's ids, new on every render); its centre is that of its own pixels
(own_pixels)."""
from __future__ import annotations

import io
import re
from dataclasses import dataclass

import cairosvg
import cv2
import numpy as np
from lxml import etree

SVG = "{http://www.w3.org/2000/svg}"
XLINK = "{http://www.w3.org/1999/xlink}"
CHANNELS = ("staff line", "ledger line", "notehead", "stem", "beam", "flag", "dot", "accidental", "rest", "arc", "barline", "signature", "other")
CHANNEL_OF_CLASS = {"staff": "staff line", "ledgerLines": "ledger line", "notehead": "notehead", "stem": "stem", "beam": "beam", "beamSpan": "beam", "flag": "flag",
                    "dots": "dot", "accid": "accidental", "rest": "rest", "mRest": "rest", "multiRest": "rest", "slur": "arc", "tie": "arc",
                    "barLine": "barline", "clef": "signature", "keySig": "signature", "keyAccid": "signature", "meterSig": "signature"}
INSTANCE_CLASSES = ("notehead", "rest", "mRest", "clef", "keyAccid")
GLYPH_INSTANCE_CLASSES = ("meterSig", "tupletNum", "artic", "fermata")  # each glyph an instance of its own (seg8 on; marks seg9 on)
KIND_OF_CLASS = {"notehead": "notehead", "rest": "rest", "mRest": "rest", "clef": "clef", "keyAccid": "key accidental",
                 "meterSig": "time digit", "tupletNum": "tuplet digit", "artic": "mark", "fermata": "mark"}
INK = 200  # a mask pixel: darker than this in its channel's own raster (thin lines are anti-aliased grey)


@dataclass(frozen=True)
class Instance:
    kind: str  # notehead, rest, clef or key accidental
    id: str  # the SVG id of the note or rest it draws (Verovio's, as in its MEI)
    glyph: str  # the SMuFL glyph drawn (e.g. E0A4, a black notehead)
    cx: float  # centre in the crop, pixels
    cy: float
    area: int  # pixels of its own colour (its interior)


def owner_class(element: etree._Element) -> str | None:
    """The first class of the nearest ancestor group that has one."""
    for g in element.iterancestors(f"{SVG}g"):
        if g.get("class"):
            return g.get("class").split()[0]
    return None


def drawing_elements(root: etree._Element) -> list[etree._Element]:
    """Elements that put ink on the page: everything but groups, styling and definitions (and what is inside those)."""
    skip = {f"{SVG}g", f"{SVG}svg", f"{SVG}style", f"{SVG}defs", f"{SVG}desc", f"{SVG}title"}
    return [e for e in root.iter() if isinstance(e.tag, str) and e.tag not in skip
            and not any(a.tag in (f"{SVG}defs", f"{SVG}style") for a in e.iterancestors())]


def only(svg: bytes, keep_drawing) -> etree._Element:
    """A copy of the SVG with only the drawing elements keep_drawing(element) accepts, and the styles and definitions they use."""
    root = etree.fromstring(svg)
    drawing = drawing_elements(root)
    kept = {e for e in drawing if keep_drawing(e)}
    for e in drawing:
        if e not in kept and e.getparent() is not None:
            e.getparent().remove(e)
    return root


def raster(root: etree._Element, color: bool = False) -> np.ndarray:
    png = cairosvg.svg2png(bytestring=etree.tostring(root), background_color="white")
    return cv2.imdecode(np.frombuffer(png, np.uint8), cv2.IMREAD_COLOR if color else cv2.IMREAD_GRAYSCALE)


def cut(image: np.ndarray, origin: tuple[int, int], shape: tuple[int, int], fill) -> np.ndarray:
    """The part of a full-page raster under the crop whose top-left corner is at origin (row, column) and whose size is shape; outside the
    raster, fill."""
    out = np.full(shape + image.shape[2:], fill, image.dtype)
    r0, c0 = origin
    rs, cs = max(r0, 0), max(c0, 0)
    re, ce = min(r0 + shape[0], image.shape[0]), min(c0 + shape[1], image.shape[1])
    if rs < re and cs < ce:
        out[rs - r0:re - r0, cs - c0:ce - c0] = image[rs:re, cs:ce]
    return out


def channel_masks(svg: bytes, origin: tuple[int, int], shape: tuple[int, int]) -> np.ndarray:
    """(len(CHANNELS), H, W) booleans: each channel's ink in the crop."""
    out = np.zeros((len(CHANNELS),) + shape, bool)
    for k, channel in enumerate(CHANNELS):
        def mine(e, channel=channel):
            return CHANNEL_OF_CLASS.get(owner_class(e), "other") == channel
        out[k] = cut(raster(only(svg, mine)), origin, shape, 255) < INK
    return out


def colour_of(index: int) -> str:
    """Instance index (0-based) as a colour whose red is 0: green and blue carry index + 1."""
    n = index + 1
    return f"#00{n >> 8:02x}{n & 255:02x}"


def instance_parts(root) -> list[tuple[str, object, list]]:
    """What gets a colour of its own: (class, owner element for the id, the elements drawn in that colour). A notehead, rest, clef or key
    accidental group is one instance; a time signature's and a tuplet number's glyphs (GLYPH_INSTANCE_CLASSES) are one each, so that the
    digits of "12" or of "3/4" stay apart."""
    out = []
    for g in root.iter(f"{SVG}g"):
        kind = (g.get("class") or "").split()[:1]
        if not kind:
            continue
        if kind[0] in INSTANCE_CLASSES:
            drawing = [e for e in g.iter() if isinstance(e.tag, str) and e.tag != f"{SVG}g"]
            owner = g if kind[0] != "notehead" else next(g.iterancestors(f"{SVG}g"))  # a head's note
            out.append((kind[0], owner, drawing))
        elif kind[0] in GLYPH_INSTANCE_CLASSES:
            out += [(kind[0], g, [use]) for use in g.iter(f"{SVG}use")]
    return out


def instances(svg: bytes, origin: tuple[int, int], shape: tuple[int, int]) -> list[Instance]:
    """Every notehead, rest, clef and key accidental drawn, and every time-signature and tuplet-number glyph, each by the pixels of its own
    colour in one raster."""
    root = only(svg, lambda e: owner_class(e) in INSTANCE_CLASSES or owner_class(e) in GLYPH_INSTANCE_CLASSES)
    found = []
    for k, (kind, owner, drawing) in enumerate(instance_parts(root)):
        for e in drawing:
            e.set("fill", colour_of(k))
            e.set("stroke", colour_of(k))
        use = next((e for e in drawing if e.tag == f"{SVG}use"), None)
        found.append((kind, owner.get("id"), (use.get(f"{XLINK}href") or use.get("href") or "#?")[1:5] if use is not None else "?"))
    bgr = cut(raster(root, color=True), origin, shape, 255)
    code = np.where(bgr[..., 2] == 0, bgr[..., 1].astype(np.int32) * 256 + bgr[..., 0], 0)  # OpenCV decodes as BGR
    out = []
    for k, (kind, owner_id, glyph) in enumerate(found):
        blob = own_pixels(code == k + 1)
        if blob is not None:
            ys, xs = blob
            out.append(Instance(KIND_OF_CLASS[kind], owner_id, glyph, float(xs.mean()), float(ys.mean()), len(ys)))
    return out


def own_pixels(mask: np.ndarray):
    """The pixels (rows, columns) of an instance's colour that are its glyph, None if there are none: the largest 8-connected region, with
    every other region of the colour inside that region's bounding box grown by its own size on each side. Two other instances' colours
    blended at a shared edge can match an instance's code exactly (their red is 0 too), leaving a few stray pixels of it far away; and a
    hollow head's ring of exact colour breaks into arcs where its strokes are thin, so the largest region alone puts a half note's centre
    on one side of it (0.6 interline off: segmentation 2026-11-26)."""
    n, labels, stats, _ = cv2.connectedComponentsWithStats(mask.astype(np.uint8), connectivity=8)
    if n < 2:
        return None
    big = 1 + int(stats[1:, cv2.CC_STAT_AREA].argmax())
    x, y, w, h = (int(v) for v in stats[big, :4])
    near = [k for k in range(1, n) if x - w <= stats[k, 0] and stats[k, 0] + stats[k, 2] <= x + 2 * w
            and y - h <= stats[k, 1] and stats[k, 1] + stats[k, 3] <= y + 2 * h]
    return np.nonzero(np.isin(labels, near))


MEI = "{http://www.music-encoding.org/ns/mei}"
XML_ID = "{http://www.w3.org/XML/1998/namespace}id"
TIMED = {f"{MEI}note", f"{MEI}chord", f"{MEI}rest", f"{MEI}space"}


ALTER = {"s": "#", "f": "b", "ss": "##", "x": "##", "ff": "bb", "n": ""}


def sounding_pitch(e) -> str | None:
    """A note's pitch as drawn.pitch spells it (step, # or b, octave: what the assembly test bed scores), None for a rest."""
    if e.tag != f"{MEI}note" or not e.get("pname"):
        return None
    accid = e.get("accid.ges") or e.get("accid") or next((a.get("accid.ges") or a.get("accid") for a in e.iter(f"{MEI}accid")), None) or "n"
    return e.get("pname").upper() + ALTER.get(accid, "") + e.get("oct", "")


def staff_of(e) -> int | None:
    """The staff a note or rest belongs to (1 upper, 2 lower): its own or its chord's @staff (cross-staff notes), else its <staff>'s @n."""
    for holder in (e, e.getparent()):
        if holder.get("staff"):
            return int(holder.get("staff").split()[0])
    staff = next(e.iterancestors(f"{MEI}staff"), None)
    return int(staff.get("n")) if staff is not None and staff.get("n", "").isdigit() else None


def beam_spans(root) -> dict[str, dict]:
    """The events a <beamSpan> joins (a beam across a barline or staff, drawn as its own SVG class), by id: its id, the event's place in
    it and its size, as for a <beam>."""
    out = {}
    for span in root.iter(f"{MEI}beamSpan"):
        members = [p.lstrip("#") for p in (span.get("plist") or "").split()]
        for place, member in enumerate(members):
            out[member] = {"id": span.get(XML_ID), "place": place, "size": len(members)}
    return out


def attributes(mei: str) -> dict[str, dict]:
    """What each note and rest of a render draws besides its head, by its id (Verovio's MEI of the same render, whose ids its SVG uses):
    its `pitch` (sounding, for scoring; None for a rest), the `staff` it belongs to (1 upper, 2 lower; cross-staff notes as written), written
    duration (`dur`: MEI's 1, 2, 4, ..., breve; a whole-bar rest `bar`), `dots`, `grace`, the accidental drawn (`accid`: MEI's s, f, n,
    ss, x, ff; None where it is only sounded), `stem` (up, down, None: MEI's, the note's or its chord's, as engraved from the MusicXML), and
    its `beam` (the beam's id, the event's place in it and the beam's size in events; None if unbeamed) and whether it is in a tuplet whose
    number is printed or not (`tuplet`: shown, hidden, None)."""
    root = etree.fromstring(mei.encode())
    spans = beam_spans(root)
    out = {}
    for e in root.iter(f"{MEI}note", f"{MEI}rest", f"{MEI}mRest"):
        host = e.getparent() if e.getparent().tag == f"{MEI}chord" else e
        accid = e.get("accid") or next((a.get("accid") for a in e.iter(f"{MEI}accid") if a.get("accid")), None)
        beam = next(e.iterancestors(f"{MEI}beam"), None)
        if beam is None and (span := spans.get(host.get(XML_ID)) or spans.get(e.get(XML_ID))) is not None:
            beam_info = span
        elif beam is not None:
            members = [m for m in beam.iter() if m.tag in TIMED and not (m.tag == f"{MEI}note" and m.getparent().tag == f"{MEI}chord")]
            place = members.index(host) if host in members else None
            beam_info = {"id": beam.get(XML_ID), "place": place, "size": len(members)}
        else:
            beam_info = None
        tuplet = next(e.iterancestors(f"{MEI}tuplet"), None)
        out[e.get(XML_ID)] = {
            "pitch": sounding_pitch(e), "staff": staff_of(e),
            "dur": "bar" if e.tag == f"{MEI}mRest" else host.get("dur"), "dots": int(host.get("dots", "0")),
            "grace": host.get("grace") is not None, "accid": accid, "stem": host.get("stem.dir"), "beam": beam_info,
            "tuplet": None if tuplet is None else ("hidden" if tuplet.get("num.visible") == "false" else "shown"),
            "tuplet ratio": None if tuplet is None else f"{tuplet.get('num', '?')}:{tuplet.get('numbase', '?')}"}
    return out


TRANSLATE_XY = re.compile(r"translate\(\s*([-\d.eE]+)[ ,]+([-\d.eE]+)")
NUMBER = re.compile(r"[-\d.eE]+")


def to_crop(svg: bytes, origin: tuple[int, int]):
    """A function from the SVG's units (inside its page margin) to crop pixels (x, y), as the raster is drawn and then cut at origin."""
    root = etree.fromstring(svg)
    inner = root.find(f"{SVG}svg")
    vb = [float(v) for v in inner.get("viewBox").split()]
    sx, sy = float(root.get("width").removesuffix("px")) / vb[2], float(root.get("height").removesuffix("px")) / vb[3]
    margin = next((g for g in inner.iter(f"{SVG}g") if "page-margin" in (g.get("class") or "")), None)
    found = TRANSLATE_XY.search(margin.get("transform") or "") if margin is not None else None
    tx, ty = (float(found.group(1)), float(found.group(2))) if found else (0.0, 0.0)
    return lambda x, y: ((x + tx - vb[0]) * sx - origin[1], (y + ty - vb[1]) * sy - origin[0])


def arcs(svg: bytes, mei: str, origin: tuple[int, int]) -> list[dict]:
    """Every tie and slur drawn: its kind, its two ends in the crop (the path's first point and its first curve's end: Verovio draws an arc
    as one curve out and one back), and the ids of the notes it joins (MEI @startid and @endid of the same render; None if not given)."""
    place = to_crop(svg, origin)
    ends_of = {}
    for e in etree.fromstring(mei.encode()).iter(f"{MEI}slur", f"{MEI}tie"):
        ends_of[e.get(XML_ID)] = ((e.get("startid") or "").lstrip("#") or None, (e.get("endid") or "").lstrip("#") or None)
    out = []
    for g in etree.fromstring(svg).iter(f"{SVG}g"):
        kind = (g.get("class") or "").split()[:1]
        if kind not in (["slur"], ["tie"]):
            continue
        path = next(g.iter(f"{SVG}path"), None)
        nums = [float(n) for n in NUMBER.findall(path.get("d") or "")] if path is not None else []
        if len(nums) < 8:
            continue
        start, end = place(nums[0], nums[1]), place(nums[6], nums[7])
        start_id, end_id = ends_of.get(g.get("id"), (None, None))
        out.append({"kind": kind[0], "start": [round(v, 2) for v in start], "end": [round(v, 2) for v in end],
                    "start_id": start_id, "end_id": end_id})
    return out
