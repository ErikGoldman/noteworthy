"""A simulated probabilistic symbol detector for the assembly test bed (2026-11-26): durations only, for now. Each drawn note or rest (whole-bar
rests aside) is read with a confidence c (Beta-distributed, mean 1 - RATE) and is right with probability c, so the confidence is calibrated by
construction; its alternative is one plausible confusion of the true length (half, double, or a dot added or lost). The event's drawn length
and dots become the detector's top choice, and `alternatives` holds both readings with their probabilities, for the lattice to search."""
import dataclasses
import random
import zlib
from fractions import Fraction

CONCENTRATION = 8.0


def confusion(drawn: Fraction, dots: int, rng) -> tuple[Fraction, int]:
    """A length a detector might read for one drawn as `drawn` with `dots` dots."""
    options = [(drawn * 2, dots), (drawn / 2, dots)]
    options.append((drawn * Fraction(3, 2), 1) if dots == 0 else (drawn * Fraction(2, 3), 0) if dots == 1 else (drawn * 2, dots))
    return rng.choice(options)


def with_duration_noise(bar, rate: float, key: str) -> None:
    """Replaces each event's drawn length and dots by the simulated detector's top choice and attaches `alternatives` [(length, dots, p)]."""
    rng = random.Random(zlib.crc32(key.encode()))
    a = (1 - rate) * CONCENTRATION
    for e in bar.events:
        if e.drawn is None or e.grace:
            continue
        c = min(max(rng.betavariate(a, CONCENTRATION - a), 1e-4), 1 - 1e-4)  # a reading is never certain either way
        other = confusion(e.drawn, e.dots, rng)
        if rng.random() < c:
            e.alternatives = [(e.drawn, e.dots, c), (other[0], other[1], 1 - c)]
        else:
            e.alternatives = [(other[0], other[1], c), (e.drawn, e.dots, 1 - c)]
            e.drawn, e.dots = other


UNCERTAIN = (0.1, 0.9)  # the existence probability given a faint true symbol or a spurious one
COMMON_LENGTHS = (Fraction(1, 4), Fraction(1, 2), Fraction(1))


def with_existence_noise(bar, rate: float, key: str) -> None:
    """Existence noise: each true event (grace notes aside) is faint with probability `rate` (its `exists` drawn from UNCERTAIN, the rest 1.0),
    and for each a spurious single note or rest of a common length is added at the same rate, in the middle of a gap between two drawn
    neighbours on a staff, its `exists` from UNCERTAIN and `spurious` set. Faint and spurious alike sit in the same range, so a probability
    there says about as much for one as for the other (calibrated only roughly)."""
    rng = random.Random(zlib.crc32(("exist/" + key).encode()))
    real = [e for e in bar.events if not e.grace]
    for e in real:
        e.exists = rng.uniform(*UNCERTAIN) if rng.random() < rate else 1.0
    for _ in range(sum(rng.random() < rate for _ in real)):
        staff = rng.choice(sorted({e.staff for e in real}))
        mine = sorted({e.x for e in real if e.staff == staff})
        if len(mine) < 2:
            continue
        k = rng.randrange(len(mine) - 1)
        model_event = next(e for e in real if e.staff == staff)
        rest = rng.random() < 0.5
        fake = dataclasses.replace(model_event, x=(mine[k] + mine[k + 1]) / 2, rest=rest, pitches=[] if rest else [rng.choice(
            [p for e in real if e.staff == staff for p in e.pitches] or ["C4"])], drawn=rng.choice(COMMON_LENGTHS), hidden_ratio=None,
            stem=None if rest else rng.choice(["up", "down"]), beam=None, dots=0, accidentals=0, voice="", onset=Fraction(0))
        fake.exists = rng.uniform(*UNCERTAIN)
        fake.spurious = True
        bar.events.append(fake)
