"""A voice's rests hidden where nothing else is drawn on its staff while the other staff plays: the staff gap (Solution Review
"silent voices", resumed 2026-12-14 with the Problem Review "Czerny turn-taking, lower voice lost"; prototype in
scratch/2026-12-14_sr_silent_voices/gap_proto.py).

Prints often draw no rest for a voice that pauses while the other hand plays (Czerny Op. 821 p039, p071: the lower voice falls
silent and nothing is drawn on its staff). The reader then writes the voice's next note where the silence begins: on held-out
renders it finds 44% of the notes on such staves, against 96% elsewhere, and drawing the rests reads them. Training has the
form in 10.7 bars per 1,000, dev 37 (Polish) and 55 (Spec 5). So, in the MusicXML before Verovio draws it, a candidate is a
drawn rest, not a whole-measure rest, of a voice whose sounding notes all stand on the rest's staff, such that
- the voice sounds a note later in the measure (a start or mid-bar silence; an end silence costs nothing to the scorer),
- the other staff sounds a note during the rest, and
- no other voice draws anything on the rest's staff during the rest.
Every candidate gets print-object="no", in drawing and label alike, so the label's hidden rest is what the image leaves blank.
The builder keeps a drawing only if it draws as intended (seq.lone_rests.drawn_as_intended).
"""
from __future__ import annotations

import xml.etree.ElementTree as ET

from seq.lone_rests import Candidate, Event, measure_events

FORM = "staff gap"


def overlaps(e: Event, rest: Event) -> bool:
    return e.onset < rest.end and e.end > rest.onset


def is_candidate(rest: Event, events: list[Event], home_staves: dict[str, set[str]]) -> bool:
    if not rest.rest or rest.hidden or rest.duration == 0 or rest.elements[0].find("rest").get("measure") == "yes":
        return False
    if home_staves.get(rest.voice) != {rest.staff}:
        return False
    sounds_later = any(not e.rest and e.voice == rest.voice and e.onset >= rest.end for e in events)
    other_staff_sounds = any(not e.rest and e.staff != rest.staff and overlaps(e, rest) for e in events)
    staff_blank = not any(e.voice != rest.voice and e.staff == rest.staff and not e.hidden and overlaps(e, rest) for e in events)
    return sounds_later and other_staff_sounds and staff_blank


def candidates(part: ET.Element) -> list[Candidate]:
    """Every candidate rest of the part, one Candidate each, in measure order."""
    if not any(s.text == "2" for s in part.iter("staves")):
        return []
    found = []
    for bar, measure in enumerate(part.findall("measure")):
        events = measure_events(measure)
        home_staves: dict[str, set[str]] = {}
        for e in events:
            if not e.rest:
                home_staves.setdefault(e.voice, set()).add(e.staff)
        for rest in events:
            if is_candidate(rest, events, home_staves):
                position = "start" if rest.onset == 0 else "mid"
                found.append(Candidate(FORM, bar, rest.staff, rest.voice, position, tuple(rest.elements)))
    return found


def hide_rests_in_staff_gaps(part: ET.Element) -> list[Candidate]:
    """Hides every candidate rest of the part (in place); returns the candidates."""
    found = candidates(part)
    for c in found:
        for rest in c.rests:
            rest.set("print-object", "no")
    return found
