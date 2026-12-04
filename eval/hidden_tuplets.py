"""Hidden tuplet spellings scored as equal (the user, 2026-12-03, Problem Review: tuplets on today's reader).

Where the print draws no tuplet number, one hidden sextuplet (6:4) and two hidden triplets (3:2) over the same six
sixteenths print alike: Heller Op. 45 p019 groups them 3+3 with its second beam, and Op. 38 p006 bar 23 under one
unbroken beam. musicdiff compares each note's tuplet types (start, continue, stop), so it charged the two triplets'
inner start and stop, 2 units a group. The reading's groups take the gold's spelling, so the types compare equal, only
where all of these hold:
  1. same notes: a run of the reading's groups and a run of gold's start and end on the same notes, of one staff and
     one voice each (voices are matched by these notes, as the scorer pairs voices by cost, not by number);
  2. same lengths: every note in the run has the same onset, length and pitches (or is a rest) on both sides;
  3. hidden on both sides: musicdiff's drawn string is empty on every note of both runs, so no number and no bracket;
  4. beams untouched: only the tuplet types change, so beams are compared as before.
Anything else (a shown number, a bracket, different notes, a nested tuplet, a group across bars or staves) is left as
written and charged as before. Each group taken this way is returned, so the scorer reports it per page.

musicdiff (m21utils.get_tuplets_type, get_tuplets_info) reads the groups; the same functions are used here, on the
same note lists (get_notes_and_gracenotes, per voice), so a group here is exactly a group the scorer charges.
"""
from __future__ import annotations

import copy
import dataclasses
from fractions import Fraction


@dataclasses.dataclass(frozen=True)
class Group:
    first: int   # indices into the voice's note list, both included
    last: int
    hidden: bool


@dataclasses.dataclass(frozen=True)
class Respelled:
    staff: int    # part index, from 0
    bar: int      # measure index, from 0, as the scorer counts
    onset: Fraction
    gold_groups: int
    reading_groups: int

    def __str__(self) -> str:
        return f"bar {self.bar} staff {self.staff} at {self.onset}: {self.reading_groups} as {self.gold_groups}"


def note_key(note, measure) -> tuple:
    """What conditions 1 and 2 compare: onset, length, grace, and pitches or rest."""
    sounding = "rest" if note.isRest else tuple(sorted(p.nameWithOctave for p in note.pitches))
    return Fraction(note.getOffsetInHierarchy(measure)), Fraction(note.quarterLength), note.duration.isGrace, sounding


def tuplet_groups(notes, m21utils) -> list[Group]:
    """The voice's tuplet groups as musicdiff reads them. A note holding more than one tuplet (nested) is in no group,
    and neither is a malformed group (a start before the last one stopped)."""
    if not notes:
        return []
    types, infos = m21utils.get_tuplets_type(notes), m21utils.get_tuplets_info(notes)
    groups, first = [], None
    for i, kinds in enumerate(types):
        kind = kinds[0] if len(kinds) == 1 else None
        if kind in ("start", "startStop"):
            first = i
        elif kind != "continue" and kind != "stop":
            first = None
            continue
        if kind in ("stop", "startStop") and first is not None:
            groups.append(Group(first, i, all(infos[j] == [""] for j in range(first, i + 1))))
            first = None
    return groups


def notes_spanned(run: list[Group]) -> int:
    return run[-1].last - run[0].first + 1


def grow(run: list[Group], groups: list[Group]) -> bool:
    """Appends to the run the next of `groups` if it starts on the note after the run's last; returns whether it did."""
    following = groups.index(run[-1]) + 1
    if following == len(groups) or groups[following].first != run[-1].last + 1:
        return False
    run.append(groups[following])
    return True


def matching_runs(ours: list[Group], theirs: list[Group], our_keys: list, their_keys: list):
    """Pairs of runs of adjacent groups, (ours, theirs), that start on the same note and span the same notes, are hidden
    throughout, and are grouped differently. A run is grown from one group on each side, the shorter side taking its
    next group, until both span as many notes or the shorter one cannot grow."""
    starting = {our_keys[group.first]: k for k, group in enumerate(ours)}
    t = 0
    while t < len(theirs):
        o = starting.get(their_keys[theirs[t].first])
        if o is None:
            t += 1
            continue
        run_ours, run_theirs = [ours[o]], [theirs[t]]
        while notes_spanned(run_ours) != notes_spanned(run_theirs):
            shorter, groups = (run_ours, ours) if notes_spanned(run_ours) < notes_spanned(run_theirs) else (run_theirs, theirs)
            if not grow(shorter, groups):
                break
        t += len(run_theirs)
        same_notes = our_keys[run_ours[0].first:run_ours[-1].last + 1] == their_keys[run_theirs[0].first:run_theirs[-1].last + 1]
        grouped_alike = [notes_spanned([g]) for g in run_ours] == [notes_spanned([g]) for g in run_theirs]
        if same_notes and not grouped_alike and all(g.hidden for g in run_ours + run_theirs):
            yield run_ours, run_theirs


DISPLAY = ("tupletActualShow", "tupletNormalShow", "bracket", "placement")


def respelled(note, kind: str, drawn) -> None:
    """The note's one tuplet with its type set to `kind` and its display (nothing drawn) taken from `drawn`, the run's
    first tuplet: musicdiff reads the display of every note that starts a group, and a respelled start may have been a
    middle note, whose display it never read. music21 freezes a parsed tuplet, so a copy replaces it; its ratio is the
    note's own, so the note's length cannot change."""
    length = note.duration.quarterLength
    tuplet = copy.deepcopy(note.duration.tuplets[0])
    tuplet.frozen = False
    tuplet.type = None if kind == "continue" else kind  # music21's own word for a middle note
    for attribute in DISPLAY:
        setattr(tuplet, attribute, getattr(drawn, attribute))
    note.duration.tuplets = (tuplet,)
    if note.duration.quarterLength != length:
        raise ValueError(f"respelling a tuplet changed a note's length, {length} to {note.duration.quarterLength}")


def voices(measure) -> list:
    return list(measure.voices) or [measure]


def respelled_voice(our_notes, our_measure, their_notes, their_measure, m21utils):
    """The runs of one reading voice respelled as one gold voice's, each as (onset, gold groups, reading groups)."""
    our_keys = [note_key(n, our_measure) for n in our_notes]
    their_keys = [note_key(n, their_measure) for n in their_notes]
    their_types = m21utils.get_tuplets_type(their_notes) if their_notes else []
    for run_ours, run_theirs in list(matching_runs(tuplet_groups(our_notes, m21utils), tuplet_groups(their_notes, m21utils),
                                                   our_keys, their_keys)):
        drawn = copy.deepcopy(our_notes[run_ours[0].first].duration.tuplets[0])
        for i, j in zip(range(run_ours[0].first, run_ours[-1].last + 1), range(run_theirs[0].first, run_theirs[-1].last + 1)):
            respelled(our_notes[i], their_types[j][0], drawn)
        yield their_keys[run_theirs[0].first][0], len(run_theirs), len(run_ours)


def with_hidden_tuplet_spellings_alike(reading, gold, m21utils) -> list[Respelled]:
    """The reading's hidden tuplet groups that meet the four conditions, respelled as gold's; returns each run taken.
    Bars pair by their place on the staff, as print fixes count them; past a bar the reading adds or drops, a bar is
    respelled only where it still holds the same notes as gold's bar of that place."""
    taken = []
    for staff, (our_part, their_part) in enumerate(zip(reading.parts, gold.parts)):
        bars = zip(our_part.getElementsByClass("Measure"), their_part.getElementsByClass("Measure"))
        for bar, (our_measure, their_measure) in enumerate(bars):
            for their_voice in voices(their_measure):
                for our_voice in voices(our_measure):
                    runs = respelled_voice(m21utils.get_notes_and_gracenotes(our_voice), our_measure,
                                           m21utils.get_notes_and_gracenotes(their_voice), their_measure, m21utils)
                    taken += [Respelled(staff, bar, onset, theirs, ours) for onset, theirs, ours in runs]
    return taken
