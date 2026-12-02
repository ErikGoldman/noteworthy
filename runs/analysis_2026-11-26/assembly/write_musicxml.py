"""MusicXML of a system as the pipeline reads it (2026-11-27), for OMR-NED: detected_bars' SystemReading and, per bar, the assembler's
placements (each event's staff, voice rank and onset: assemble_model3.assembled(..., placements)).

One part, two staves. The first bar carries divisions, the key (the first key signature read on the upper staff), a time signature where
one is drawn in the system (mid-system ones in their bar), and each staff's first clef; a later clef goes by its staff's events in the bar it is
drawn in: before them at the bar's start, after them at the next bar's start, between them at the next one's onset (clefs_by_bar).
Per bar, per staff, per voice (rank r: voice r + 1 on the upper staff, r + 5 on the lower, as OLiMPiC numbers them): events in onset
order, a gap before one as <forward>, voices apart by <backup> to the bar's start; a chord's notes with <chord/>. An event sounds
until the next one in its voice (voice_timings); one sounding 2/3, 4/5, 4/7 or 8/9 of its written length is in a tuplet, written with
<time-modification> and <tuplet> start and stop (tuplet_spans: the number printed over its beam, shown, else 3, 5, 7 or 9, hidden).
Beams by the events' beam groups within a voice; ties and slurs by the arcs; each pitch's drawn accidental; stems; grace notes before the
main note they precede (no slash yet); articulations and fermatas (detector seg9 on); a bar's closing barline's style
(final, double: read_barlines.barline_style). Key changes at the start of the bar they open
(keys_by_bar). Not written yet: ottava lines, dynamics and other directions."""
from __future__ import annotations

import bisect
import math

from collections import Counter
from dataclasses import dataclass
from fractions import Fraction
from xml.sax.saxutils import escape

STATS = Counter()  # the writer's lenient repairs, reported by its caller
DIVISIONS = 3360  # 2^5 * 3 * 5 * 7: 128ths, and triplets, quintuplets and septuplets of them; a system needing finer takes more (system_divisions)
TYPE_OF_LENGTH = {Fraction(8): "breve", Fraction(4): "whole", Fraction(2): "half", Fraction(1): "quarter", Fraction(1, 2): "eighth",
                  Fraction(1, 4): "16th", Fraction(1, 8): "32nd", Fraction(1, 16): "64th", Fraction(1, 32): "128th"}
TUPLET_OF_RATIO = {Fraction(2, 3): (3, 2), Fraction(4, 5): (5, 4), Fraction(4, 7): (7, 4), Fraction(8, 9): (9, 8)}
ACCIDENTAL_NAME = {"s": "sharp", "f": "flat", "n": "natural", "x": "double-sharp", "ff": "flat-flat"}
CLEF_OF_GLYPH = {"E050": ("G", 2), "E07A": ("G", 2), "E062": ("F", 4), "E07C": ("F", 4)}


def base_and_dots(written: Fraction) -> tuple[str, int]:
    """The note type and dots of a written length."""
    for dots in range(3):
        base = written / (2 - Fraction(1, 2 ** dots))
        if base in TYPE_OF_LENGTH:
            return TYPE_OF_LENGTH[base], dots
    return "quarter", 0


BEAMS_OF_TYPE = {"eighth": 1, "16th": 2, "32nd": 3, "64th": 4, "128th": 5}


def beam_levels(e, members: list) -> list[tuple[int, str]]:
    """The note's beams per level (1 the outer): at each level a note with that many beams continues the line its neighbours in the group
    share (begin, continue, end), or, alone at its level, hooks forward (first in the group) or backward."""
    if len(members) < 2 or e not in members:
        return []
    count = lambda m: BEAMS_OF_TYPE.get(base_and_dots(getattr(m, "written", m.drawn))[0], 0) if m.drawn is not None else 0
    k = members.index(e)
    out = []
    for level in range(1, count(e) + 1):
        left = k > 0 and count(members[k - 1]) >= level
        right = k + 1 < len(members) and count(members[k + 1]) >= level
        kind = ("continue" if left and right else "end" if left else "begin" if right else
                "forward hook" if k == 0 or (k + 1 < len(members) and level > 1 and count(members[k + 1]) >= level - 1 and not left) else "backward hook")
        out.append((level, kind))
    return out


def pitch_xml(pitch: str) -> str:
    step, octave, alter = pitch[0], pitch[-1], pitch[1:-1]
    value = {"#": 1, "##": 2, "b": -1, "bb": -2}.get(alter, 0)
    return f"<pitch><step>{step}</step>{f'<alter>{value}</alter>' if value else ''}<octave>{octave}</octave></pitch>"


def divisions(length: Fraction, per_quarter: int) -> int:
    """A length in quarters as MusicXML durations at per_quarter divisions a quarter; exact (system_divisions makes it so)."""
    units = length * per_quarter
    assert units.denominator == 1, (length, per_quarter)
    return int(units)


def system_divisions(bars: list[tuple]) -> int:
    """The system's divisions a quarter: DIVISIONS, times what the onsets and bar lengths need beyond it (a nine-tuplet's ninths), so
    that every duration written, a difference of those, is a whole number."""
    per_quarter = DIVISIONS
    for length, _, placements, _ in bars:
        for t in [length] + [place[2] for place in placements.values()]:
            per_quarter = math.lcm(per_quarter, Fraction(t).denominator)
    return per_quarter


def clef_xml(staff: int, glyph: str, line_from_position: int | None = None) -> str:
    sign, line = CLEF_OF_GLYPH.get(glyph, ("C", 3 if line_from_position is None else line_from_position))
    return f'<clef number="{staff}"><sign>{sign}</sign><line>{line}</line></clef>'


def time_xml(signature) -> str:
    _, _, beats, beat_type, symbol = signature
    attribute = f' symbol="{symbol}"' if symbol else ""
    return f"<time{attribute}><beats>{beats}</beats><beat-type>{beat_type}</beat-type></time>"


ARTICULATION_XML = {"staccato": "staccato", "accent": "accent", "tenuto": "tenuto", "staccatissimo": "staccatissimo",
                    "strong accent": "strong-accent"}


def marks_xml(marks: list[str]) -> list[str]:
    """An event's articulations and fermata as MusicXML notations."""
    out = []
    articulations = [f"<{ARTICULATION_XML[m]}/>" for m in marks if m in ARTICULATION_XML]
    if articulations:
        out.append("<articulations>" + "".join(articulations) + "</articulations>")
    if "fermata" in marks:
        out.append("<fermata/>")
    return out


def grace_xml(g, voice_number: int, staff: int) -> list[str]:
    """A grace note (or chord) as written before its main note: no duration, its written type."""
    type_name, _ = base_and_dots(getattr(g, "written", g.drawn) or Fraction(1, 2))
    out = []
    for n, p in enumerate(dict.fromkeys(g.pitches)):
        accidental = ACCIDENTAL_NAME.get(getattr(g, "accidental_of", {}).get(p))
        out.append("<note><grace/>" + ("<chord/>" if n else "") + pitch_xml(p) + f"<voice>{voice_number}</voice><type>{type_name}</type>"
                   + (f"<accidental>{accidental}</accidental>" if accidental else "") + (f"<stem>{g.stem}</stem>" if g.stem else "")
                   + f"<staff>{staff}</staff></note>")
    return out


@dataclass
class Timed:
    """An event of a voice as written: its onset, written length (None for a whole-bar rest), the length it sounds and its tuplet ratio
    (1 for none)."""
    event: object
    onset: Fraction
    written: Fraction | None
    sounding: Fraction
    ratio: Fraction


def voice_timings(events: list, placements: dict, bar_length: Fraction) -> list[Timed]:
    """Each event of a voice (in onset order) as written: it sounds until the next one; where that is 2/3, 4/5, 4/7 or 8/9 of its written length
    it is that tuplet; longer, it sounds its written length (a <forward> fills the rest); shorter, it is cut. The last sounds as its beam
    group's tuplet if it has one, else its written length, never past the bar's end."""
    out, group_ratio = [], {}
    for k, e in enumerate(events):
        onset = placements[id(e)][2]
        written = getattr(e, "written", e.drawn) if e.drawn is not None else None
        if written is None:
            out.append(Timed(e, onset, None, bar_length - onset, Fraction(1)))
            continue
        following = placements[id(events[k + 1])][2] if k + 1 < len(events) else None
        gap = (following - onset) if following is not None else None
        ratio = gap / written if gap is not None else group_ratio.get(e.beam, e.drawn / written)
        if ratio in TUPLET_OF_RATIO:
            sounding = written * ratio
            if e.beam is not None:
                group_ratio[e.beam] = ratio
        else:
            sounding = gap if gap is not None and gap < written else written
            ratio = Fraction(1)
        out.append(Timed(e, onset, written, min(sounding, bar_length - onset) if bar_length > onset else sounding, ratio))
    return out


@dataclass
class TupletPlace:
    actual: int
    normal: int
    start: bool
    stop: bool
    shown: bool  # its number printed (read by the detector), else hidden as an unprinted tuplet is


def tuplet_spans(timed: list[Timed]) -> dict[int, TupletPlace]:
    """Each tuplet note's place in its tuplet, by id of its event. A run of notes back to back in one beam group (or unbeamed) at one
    ratio is cut into tuplets each `actual` of its own shortest written length long (joining runs across beams scored worse, 2026-11-27):
    actual the number printed over its group (6 is 6:4) or else 3, 5, 7 or 9 for 2/3, 4/5, 4/7, 8/9 with the number hidden, as OLiMPiC writes
    them. A run that does not end a whole tuplet is closed where it ends, and counted."""
    out, run = {}, []

    def close():
        if not run:
            return
        number = getattr(run[0].event, "printed_tuplet", None)
        if number and (number * run[0].ratio).denominator != 1:  # the timing gave the run another ratio than its number's
            STATS["printed tuplet numbers at another ratio"] += 1
            number = None
        actual = number or TUPLET_OF_RATIO[run[0].ratio][0]
        normal = int(actual * run[0].ratio)
        chunk, filled = [], Fraction(0)
        for k, t in enumerate(run):
            chunk.append(t); filled += t.written
            whole = actual * min(c.written for c in chunk)
            if filled >= whole or k == len(run) - 1:
                if filled < whole:
                    STATS["tuplets closed short of their length"] += 1
                for j, c in enumerate(chunk):
                    out[id(c.event)] = TupletPlace(actual, normal, j == 0, j == len(chunk) - 1, number is not None)
                chunk, filled = [], Fraction(0)
        run.clear()

    for t in timed:
        joins = run and t.ratio == run[-1].ratio and t.event.beam == run[-1].event.beam and t.onset == run[-1].onset + run[-1].sounding
        if not joins:
            close()
        if t.ratio != 1 and t.written is not None:
            run.append(t)
    close()
    return out


def tuplet_xml(place: TupletPlace) -> list[str]:
    """The note's <tuplet> notations: a start (no bracket on a beamed group; its number hidden if unprinted) and a stop."""
    out = []
    if place.start:
        out.append('<tuplet type="start" bracket="no"' + ("" if place.shown else ' show-number="none"') + "/>")
    if place.stop:
        out.append('<tuplet type="stop"/>')
    return out


def voice_notes(events: list, placements: dict, bar_length: Fraction, voice_number: int, staff: int, arcs_at: dict, per_quarter: int,
                graces: dict | None = None, clefs: list[tuple[Fraction, str]] = ()) -> tuple[list[str], Fraction]:
    """One voice's notes in a bar, and how far into the bar they run; graces: each main event's grace notes, written before it; clefs:
    the staff's clef changes within the bar, (onset, glyph), each written before the voice's first note at or after its onset."""
    pending = sorted(clefs, key=lambda c: c[0])
    def clefs_until(onset):
        while pending and pending[0][0] <= onset:
            out.append(f"<attributes>{clef_xml(staff, pending.pop(0)[1])}</attributes>")
    events = sorted(events, key=lambda e: placements[id(e)][2])
    timed = voice_timings(events, placements, bar_length)
    tuplets = tuplet_spans(timed)
    out, cursor = [], Fraction(0)
    beam_members = {}
    for e in events:
        if e.beam is not None:
            beam_members.setdefault(e.beam, []).append(e)
    for t in timed:
        e = t.event
        if t.onset > cursor:
            out.append(f"<forward><duration>{divisions(t.onset - cursor, per_quarter)}</duration></forward>")
            cursor = t.onset
        clefs_until(t.onset)
        for g in (graces or {}).get(id(e), []):
            out += grace_xml(g, voice_number, staff)
        if t.written is None:  # a whole-bar rest
            out.append(f'<note><rest measure="yes"/><duration>{divisions(t.sounding, per_quarter)}</duration><voice>{voice_number}</voice>'
                       f"<staff>{staff}</staff></note>")
            cursor = bar_length
            continue
        type_name, dots = base_and_dots(t.written)
        tuplet = tuplets.get(id(e))
        beams = beam_levels(e, beam_members.get(e.beam, []))
        pitches = list(dict.fromkeys(e.pitches)) or [None]
        for n, p in enumerate(pitches):
            parts = ["<note>"]
            if n:
                parts.append("<chord/>")
            parts.append("<rest/>" if p is None else pitch_xml(p))
            parts.append(f"<duration>{divisions(t.sounding, per_quarter)}</duration>")
            ties = arcs_at.get((id(e), p, "tie"), [])
            parts += [f'<tie type="{kind}"/>' for kind in ties]
            parts.append(f"<voice>{voice_number}</voice><type>{type_name}</type>" + "<dot/>" * dots)
            accidental = ACCIDENTAL_NAME.get(getattr(e, "accidental_of", {}).get(p)) if p else None
            if accidental:
                parts.append(f"<accidental>{accidental}</accidental>")
            if tuplet:
                parts.append(f"<time-modification><actual-notes>{tuplet.actual}</actual-notes><normal-notes>{tuplet.normal}</normal-notes></time-modification>")
            if e.stem and p is not None:
                parts.append(f"<stem>{e.stem}</stem>")
            parts.append(f"<staff>{staff}</staff>")
            if n == 0 and p is not None:
                parts += [f'<beam number="{level}">{kind}</beam>' for level, kind in beams]
            notations = [f'<tied type="{kind}"/>' for kind in ties]
            if n == 0:
                notations += [f'<slur type="{kind}" number="{number}"/>' for kind, number in arcs_at.get((id(e), "slur"), [])]
                notations += tuplet_xml(tuplet) if tuplet else []
                notations += marks_xml(getattr(e, "marks", []))
            if notations:
                parts.append("<notations>" + "".join(notations) + "</notations>")
            parts.append("</note>")
            out.append("".join(parts))
        cursor = t.onset + t.sounding
    clefs_until(bar_length)
    return out, cursor


def keys_by_bar(keys: list[tuple[float, int]], bars: list[tuple], edges_px: list[float], width: int) -> list[int | None]:
    """The key written at each bar's start (None: no change; the first bar's is C where none is read), each signature by the bar it is
    drawn in: at that bar's start if drawn before its first seated event (the system's opening signature, or a change after a barline),
    at the next bar's if drawn after its last (a change drawn before a barline). One drawn after the system's last bar (a courtesy
    signature for the next system) or between a bar's events is counted and left out."""
    out = [None] * len(bars)
    for x, fifths in sorted(keys):
        b = min(max(bisect.bisect_right(edges_px, x) - 1, 0), len(bars) - 1)
        _, events, placements, _ = bars[b]
        xs = [e.x * width for e in events if id(e) in placements]
        if not xs or x < min(xs):
            out[b] = fifths
        elif x > max(xs) and b + 1 < len(bars):
            out[b + 1] = fifths
        else:
            STATS["key signatures drawn after the system's last bar or between notes"] += 1
    return out


def clefs_by_bar(clefs: list[tuple[int, float, str]], bars: list[tuple], edges_px: list[float], width: int) -> list[dict]:
    """Where each clef is written, by the bar it is drawn in and its staff's seated events there: before the first, at the bar's start;
    after the last, at the next bar's start (where engravers draw the next bar's clef, before the barline), or at the end of the
    system's last bar; between, at the onset of the next. Per bar, per staff: (the clef at the bar's start or None, [(onset, glyph) of
    the changes within it]); clefs on staves the system does not have are counted and left out."""
    out = [{staff: [None, []] for staff in (1, 2)} for _ in bars]
    for staff, x, glyph in sorted(clefs, key=lambda c: c[1]):
        if staff not in (1, 2):
            STATS["clefs read on no staff of the system's two"] += 1
            continue
        b = min(max(bisect.bisect_right(edges_px, x) - 1, 0), len(bars) - 1)
        _, events, placements, _ = bars[b]
        onsets_after = [placements[id(e)][2] for e in events
                        if id(e) in placements and placements[id(e)][0] == str(staff) and e.x * width > x]
        any_before = any(id(e) in placements and placements[id(e)][0] == str(staff) and e.x * width < x for e in events)
        if not any_before:
            out[b][staff][0] = glyph
        elif onsets_after:
            out[b][staff][1].append((min(onsets_after), glyph))
        elif b + 1 < len(bars):
            out[b + 1][staff][0] = glyph
        else:
            out[b][staff][1].append((bars[b][0], glyph))
    return out


def next_in_voice(bars: list[tuple]) -> dict:
    """Each seated event's successor in its voice across the system (staff and voice rank, by bar then onset): the event a tie from it
    must end on."""
    lanes = {}
    for b, (_, events, placements, _) in enumerate(bars):
        for e in events:
            if id(e) in placements:
                staff, rank, onset = placements[id(e)]
                lanes.setdefault((staff, rank), []).append((b, onset, e))
    out = {}
    for lane in lanes.values():
        lane.sort(key=lambda t: (t[0], t[1]))
        out.update({id(x[2]): y[2] for x, y in zip(lane, lane[1:])})
    return out


def arc_kind(ea, eb, kind: str, following: dict, seated: set) -> str:
    """A tie where the two share a note (letter and octave: a tie's end may have had its alteration misread) and the second is the next
    event in the first's voice, else a slur; the bridge's reading where either is not seated. The bridge cannot see voices, and called
    a tie a slur wherever another voice's chord stood between the two (258 of dev's ties)."""
    if id(ea) not in seated or id(eb) not in seated:
        return kind
    shared = {p[0] + p[-1] for p in ea.pitches} & {p[0] + p[-1] for p in eb.pitches}
    return "tie" if shared and following.get(id(ea)) is eb else "slur"


def arcs_by_event(reading, bars: list[tuple]) -> dict:
    """For each event: its ties per pitch ('start', 'stop') and its slurs ((type, number)), from the reading's arcs between chords, each
    arc's kind by arc_kind."""
    out = {}
    slur_number = 0
    following = next_in_voice(bars)
    seated = {k for _, _, placements, _ in bars for k in placements}
    for a, b, kind in dict.fromkeys(reading.arcs):  # an arc read twice between the same chords is one
        ea, eb = reading.events[a], reading.events[b]
        if arc_kind(ea, eb, kind, following, seated) == "tie":
            for p in set(ea.pitches) & set(eb.pitches):
                out.setdefault((id(ea), p, "tie"), []).append("start")
                out.setdefault((id(eb), p, "tie"), []).append("stop")
        else:
            slur_number = slur_number % 6 + 1
            out.setdefault((id(ea), "slur"), []).append(("start", slur_number))
            out.setdefault((id(eb), "slur"), []).append(("stop", slur_number))
    return out


def system_musicxml(reading, bars: list[tuple], width: int, keys: list[tuple[float, int]], clefs: list[tuple[int, float, str]]) -> str:
    """The system's MusicXML. bars: per bar (length, events, placements, graces: each main event's grace notes); clefs: (staff, x in
    pixels, glyph) read; keys: (x in pixels, fifths) read (keys_by_bar)."""
    arcs_at = arcs_by_event(reading, bars)
    edges_px = [e * width for e in reading.edges]
    written_clefs = clefs_by_bar(clefs, bars, edges_px, width)
    written_keys = keys_by_bar(keys, bars, edges_px, width)
    per_quarter = system_divisions(bars)
    measures = []
    for b, (length, events, placements, graces) in enumerate(bars):
        left, right = (edges_px[b], edges_px[b + 1]) if b + 1 < len(edges_px) else (edges_px[-2], edges_px[-1])
        attributes = []
        if b == 0:
            attributes.append(f"<divisions>{per_quarter}</divisions>")
        if b == 0 or written_keys[b] is not None:
            attributes.append(f"<key><fifths>{written_keys[b] or 0}</fifths></key>")
        signature = next((s for s in reading.signatures if (b == 0 and s[0] < right) or left <= s[0] < right), None)
        if signature:
            attributes.append(time_xml(signature))
        if b == 0:
            attributes.append("<staves>2</staves>")
        changes = written_clefs[b]
        for staff in (1, 2):
            if changes[staff][0]:
                attributes.append(clef_xml(staff, changes[staff][0]))
        body = [f"<attributes>{''.join(attributes)}</attributes>"] if attributes else []
        cursor = Fraction(0)
        for staff in (1, 2):
            ranks = sorted({placements[id(e)][1] for e in events if id(e) in placements and placements[id(e)][0] == str(staff)})
            for r in ranks:
                if cursor:
                    body.append(f"<backup><duration>{divisions(cursor, per_quarter)}</duration></backup>")
                mine = [e for e in events if id(e) in placements and placements[id(e)][0] == str(staff) and placements[id(e)][1] == r]
                notes, cursor = voice_notes(mine, placements, length, r + 1 if staff == 1 else r + 5, staff, arcs_at, per_quarter, graces,
                                            changes[staff][1] if r == ranks[0] else ())
                body += notes
        if reading.barline_styles[b] != "regular":
            body.append(f'<barline location="right"><bar-style>{reading.barline_styles[b]}</bar-style></barline>')
        measures.append(f'<measure number="{b + 1}">' + "".join(body) + "</measure>")
    return ('<?xml version="1.0" encoding="UTF-8"?>\n<score-partwise version="3.1"><part-list><score-part id="P1"><part-name>'
            + escape("Piano") + '</part-name></score-part></part-list><part id="P1">' + "".join(measures) + "</part></score-partwise>\n")
