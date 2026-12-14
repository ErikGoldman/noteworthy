"""A meter as the chain and the rhythm prior see it: the bar's length and whether it is compound, its beat a dotted
value (6/8, 9/8, 12/8, 6/16). The class decides how notes group: three eighths beamed are one beat in 6/8 and a
triplet's worth of time in 2/4, so a reading that marks them 3in2 is a slip in one and the print in the other."""
from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction

from ..lmx_tuplets import measure_spans


@dataclass(frozen=True, order=True)
class Meter:
    length: Fraction    # quarters
    compound: bool

    def __str__(self) -> str:
        return f"{self.length}{' compound' if self.compound else ''}"

    @staticmethod
    def parse(text: str) -> "Meter":
        length, _, kind = text.partition(" ")
        return Meter(Fraction(length), kind == "compound")


def is_compound(beats: int, beat_type: int) -> bool:
    """A beat of three: 6, 9, 12 or 15 of an eighth or shorter."""
    return beats % 3 == 0 and beats > 3 and beat_type >= 8


def written_meter(tokens: list[str]) -> Meter | None:
    """The first time signature among tokens, as a Meter."""
    beats = next((t for t in tokens if t.startswith("beats:")), None)
    kind = next((t for t in tokens if t.startswith("beat-type:")), None)
    if beats is None or kind is None:
        return None
    n, d = int(beats.split(":")[1]), int(kind.split(":")[1])
    return Meter(Fraction(4 * n, d), is_compound(n, d))


def meters_in_force(systems: list[str], carried: Meter | None = None) -> list[list[Meter | None]]:
    """Per system, per measure: the meter of the last signature written up to it, carried across systems."""
    out, meter = [], carried
    for lmx in systems:
        tokens = lmx.split()
        row = []
        for start, end in measure_spans(tokens):
            meter = written_meter(tokens[start:end]) or meter
            row.append(meter)
        out.append(row)
    return out


# Lengths a compound meter can have (6/16, 6/8, 9/8, 12/8, 15/8), each a state beside the simple meter of that length.
COMPOUND_LENGTHS = [Fraction(3, 2), Fraction(3), Fraction(9, 2), Fraction(6), Fraction(15, 2)]
