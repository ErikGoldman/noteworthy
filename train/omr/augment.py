"""Training-time augmentation of (image, masks) crops.

Geometric transforms are applied identically to the image and the masks;
photometric degradations touch the image only. Two regimes:

* capture: what a phone photo / screenshot / scan does to an engraved page
  (perspective, blur, JPEG, uneven lighting, dark page borders, faded lines).
* handwriting: approximates why manuscripts are harder than engravings --
  wobbly lines (smooth elastic warp), uneven stroke weight, symbols that drift
  off their nominal positions, and broken/faint strokes. Real handwriting
  (MUSCIMA++) is mixed in separately; this regime makes rendered pages
  (especially the Petaluma font) look less mechanically perfect.
"""
from __future__ import annotations

import functools
from dataclasses import dataclass

import cv2
import numpy as np

from .channels import CHANNEL_INDEX, map_packed, unpack_masks


def _smooth_field(rng: np.random.Generator, shape: tuple[int, int], sigma: float, amplitude: float) -> np.ndarray:
    h, w = shape
    # Generate at low resolution and upsample: equivalent to a large-sigma blur, much cheaper.
    step = max(1, int(sigma / 2))
    small = rng.standard_normal((h // step + 2, w // step + 2)).astype(np.float32)
    small = cv2.GaussianBlur(small, (0, 0), 2.0)
    # Centred before scaling: on a wide crop the grid is about 3 by 8, the blur leaves it nearly
    # flat, and scaling an uncentred grid by its tiny std made its mean an offset of hundreds of
    # grey levels, the whole crop black or white (EXPERIMENTS.md, 2026-11-19).
    small -= small.mean()
    small /= small.std() + 1e-6
    return cv2.resize(small, (w, h), interpolation=cv2.INTER_CUBIC) * amplitude


def _remap(image: np.ndarray, packed_masks: np.ndarray, map_x: np.ndarray, map_y: np.ndarray):
    image = cv2.remap(image, map_x, map_y, cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT, borderValue=255)
    return image, map_packed(packed_masks, lambda m: cv2.remap(m, map_x, map_y, cv2.INTER_NEAREST, borderMode=cv2.BORDER_CONSTANT, borderValue=0))


def elastic(rng: np.random.Generator, image: np.ndarray, masks: np.ndarray, interline: float):
    h, w = image.shape
    sigma = interline * rng.uniform(2.0, 5.0)
    amp = interline * rng.uniform(0.1, 0.35)
    gx, gy = np.meshgrid(np.arange(w, dtype=np.float32), np.arange(h, dtype=np.float32))
    return _remap(image, masks, gx + _smooth_field(rng, (h, w), sigma, amp), gy + _smooth_field(rng, (h, w), sigma, amp))


def perspective(rng: np.random.Generator, image: np.ndarray, masks: np.ndarray, max_shift_frac: float = 0.03):
    h, w = image.shape
    src = np.float32([[0, 0], [w, 0], [w, h], [0, h]])
    dst = src + rng.uniform(-max_shift_frac, max_shift_frac, src.shape).astype(np.float32) * np.float32([w, h])
    m = np.linalg.inv(cv2.getPerspectiveTransform(src, dst))
    gx, gy = np.meshgrid(np.arange(w, dtype=np.float32), np.arange(h, dtype=np.float32))
    denom = m[2, 0] * gx + m[2, 1] * gy + m[2, 2]
    map_x = ((m[0, 0] * gx + m[0, 1] * gy + m[0, 2]) / denom).astype(np.float32)
    map_y = ((m[1, 0] * gx + m[1, 1] * gy + m[1, 2]) / denom).astype(np.float32)
    return _remap(image, masks, map_x, map_y)


def stroke_weight(rng: np.random.Generator, image: np.ndarray, interline: float, thin: bool = True) -> np.ndarray:
    """Thicken or (when `thin`) thin ink, optionally varying smoothly across the crop (like pen
    pressure). Thinning erases strokes no thicker than twice the kernel's radius outright."""
    radius = max(1, int(round(interline * 0.06)))
    kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * radius + 1, 2 * radius + 1))
    heavier = cv2.erode(image, kernel)
    lighter = cv2.dilate(image, kernel)
    t = _smooth_field(rng, image.shape, interline * 6, 1.0)
    t = np.clip(t + rng.uniform(-0.8, 0.8), -1 if thin else 0, 1)
    out = np.where(t > 0, image * (1 - t) + heavier * t, image * (1 + t) - lighter * t)
    return out.astype(np.uint8)


@dataclass(frozen=True)
class InkBleed:
    """Ink spread into the paper, drawn on `share` of crops: a Gaussian blur of `blur` interlines, then every pixel
    darker than `level` of the way from the crop's ink to its paper taken as ink (ranges, drawn per crop). White gaps
    narrower than the blur reaches close (a grace's two flags fuse into one wedge, its flag joins a beam beside it),
    and every stroke grows. The threshold sits between the crop's own ink and paper tones, as binarize's does, so
    grey paper is not blackened."""
    blur: tuple[float, float]
    level: tuple[float, float]
    share: float

    def apply(self, rng: np.random.Generator, image: np.ndarray, interline: float) -> np.ndarray:
        blurred = cv2.GaussianBlur(image, (0, 0), rng.uniform(*self.blur) * interline)
        ink, paper = np.percentile(image, 1), np.median(image)
        threshold = ink + rng.uniform(*self.level) * (paper - ink)
        return np.where(blurred < threshold, 0, 255).astype(np.uint8)


@dataclass(frozen=True)
class InkPooling:
    """Ink pooled in narrow white, drawn on `share` of crops: a morphological closing of the ink with a disc
    `width` interlines across (a range, drawn per crop). White narrower than the disc fills (a grace's flags fuse,
    its flag joins the beam beside it) while strokes keep their thickness, so beams stay as thick as the scans'
    (Problem Review: scan beam runs 0.35-0.38 interline, about Verovio's) where bleed thickens them to 0.52-0.61."""
    width: tuple[float, float]
    share: float

    def apply(self, rng: np.random.Generator, image: np.ndarray, interline: float) -> np.ndarray:
        radius = max(1, round(rng.uniform(*self.width) * interline / 2))
        disc = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * radius + 1, 2 * radius + 1))
        return cv2.morphologyEx(image, cv2.MORPH_OPEN, disc)  # ink is dark: opening the white closes the ink


Bleed = InkBleed | InkPooling

# The Problem Review's bleed, the setting that made renders fail like the scans (0.08 interline, 215 of 255): every
# draw closes Verovio's 0.2-interline white between a grace's flags, none a third of an interline. It overshoots the
# scans' grace strokes (beam runs 0.52-0.61 interline against 0.35-0.38), and its pilot at share 0.15 failed (Q13).
HEAVY_BLEED = InkBleed(blur=(0.07, 0.10), level=(210 / 255, 225 / 255), share=0.15)


@dataclass(frozen=True)
class UnevenBeamInk:
    """Beams printed in two tones, drawn on `share` of crops: the top `dark_share` of each beam's height keeps its
    ink, the rest is paler, `pale_level` of the way from the crop's ink to its paper and mottled by noise of `mottle`
    that span (ranges, drawn per crop). Ink is only lightened, and only on beams (and the odd heavy slur, which
    beam_mask cannot tell from one): paper, a white head's hollow and the white between stacked beams stay as they
    are, so the label still says what is drawn.
    The First Edition of Mendelssohn's Op. 53 prints its heavy single beams so (about 0.85 interline high; down a
    column 66 at the top to 112 at the bottom, on paper 205). The reader took each for two beams: 29 of 38 short notes
    of one system read as 16ths, 1 with the beams repainted in one tone (hidden-tuplets Solution Review, 2026-12-08)."""
    share: float
    dark_share: tuple[float, float] = (0.25, 0.45)
    pale_level: tuple[float, float] = (0.2, 0.5)
    mottle: tuple[float, float] = (0.03, 0.08)

    def apply(self, rng: np.random.Generator, image: np.ndarray, interline: float) -> np.ndarray:
        beams = beam_mask(image, interline)
        depth_down, depth_up = run_depths(beams), run_depths(beams[::-1])[::-1]
        share_of_height_above = (depth_down - 1) / np.maximum(depth_down + depth_up - 1, 1)
        pale = beams & (share_of_height_above >= rng.uniform(*self.dark_share))
        ink, paper = np.percentile(image, 1), np.median(image)
        tone = ink + (paper - ink) * (rng.uniform(*self.pale_level)
                                      + _fine_noise(rng, image.shape, rng.uniform(*self.mottle)))
        return np.where(pale, np.maximum(image, np.clip(tone, 0, 255)), image).astype(np.uint8)


# Beams found as ink in rows at least BEAM_MIN_LENGTH long (stems and most text are shorter) and in columns at least
# BEAM_MIN_HEIGHT high (staff lines, ledger lines, slurs and ties are thinner), in interlines, in pieces at least
# BEAM_MIN_ELONGATION times as long as they are high. The interline is only the crop's estimate
# (seq.data.CROP_INTERLINES), up to half the true one on a crop of one staff, where noteheads pass the first two tests;
# their shape fails the third. A row run in a beam of height t and slope s is about t / s long: a half-interline beam
# is found up to a slope of a third.
BEAM_MIN_LENGTH = 1.5
BEAM_MIN_HEIGHT = 0.35
BEAM_MIN_ELONGATION = 3


def beam_mask(image: np.ndarray, interline: float) -> np.ndarray:
    ink, paper = np.percentile(image, 1), np.median(image)
    inked = (image < (ink + paper) / 2).astype(np.uint8)
    long_rows = cv2.morphologyEx(inked, cv2.MORPH_OPEN, np.ones((1, odd_pixels(BEAM_MIN_LENGTH * interline)), np.uint8))
    tall = cv2.morphologyEx(long_rows, cv2.MORPH_OPEN, np.ones((odd_pixels(BEAM_MIN_HEIGHT * interline), 1), np.uint8))
    _, pieces, stats, _ = cv2.connectedComponentsWithStats(tall)
    width, area = stats[:, cv2.CC_STAT_WIDTH], stats[:, cv2.CC_STAT_AREA]
    elongated = width * width >= BEAM_MIN_ELONGATION * area  # width over mean height (area / width)
    elongated[0] = False  # the background
    return elongated[pieces]


def odd_pixels(length: float) -> int:
    """A kernel's length: odd, so that it is centred on its anchor (an even one shifts what it opens by a pixel)."""
    return 2 * round((length - 1) / 2) + 1


def run_depths(mask: np.ndarray) -> np.ndarray:
    """For each pixel of the mask, how many of its column's pixels from the top of its vertical run down to it,
    itself included; 0 off the mask."""
    depths = np.zeros(mask.shape, np.int32)
    for row in range(mask.shape[0]):
        depths[row] = (depths[row - 1] + 1) * mask[row] if row else mask[row]
    return depths


def _fine_noise(rng: np.random.Generator, shape: tuple[int, int], sd: float) -> np.ndarray:
    """Pixel noise blurred over a pixel or so, as a print's mottled ink; `sd` after the blur."""
    noise = cv2.GaussianBlur(rng.standard_normal(shape).astype(np.float32), (0, 0), 1.0)
    return noise * (sd / (noise.std() + 1e-6))


@dataclass(frozen=True)
class FingeringBesideHeads:
    """Fingering digits printed just left of noteheads, at the head's height, drawn on `share` of crops: a `density`
    share of the heads found (notehead_boxes) get a digit 1-5 `height` interlines tall with `gap` interlines of paper
    before the head, a chord's heads on `stacked` of them a digit each, one over the other (ranges drawn per crop).
    Digits are OpenCV's Hershey glyphs, one font and stroke weight per crop, so no font file is needed. A digit goes
    only where it covers nothing but paper and staff lines (not an accidental, a stem or another digit), and the label
    is unchanged: LMX has no fingering, and the reader is to learn that a digit there is not a sign.
    Dev prints put fingering there (Sibley p009 bar 11: a 2 left of F3 and of B2, read F##3 and B2-natural); with the
    digit whited out the reader drops the invented sign on 8 of 10 such heads (accidentals Solution Review, G1,
    2026-12-10). Verovio draws fingering above or below the staff, and the training scores have little: 0.3 per 100
    notes in 2% of the PDMX scores, none placed left of a head (Q3)."""
    share: float
    density: tuple[float, float] = (0.2, 0.6)
    height: tuple[float, float] = (0.8, 1.15)
    gap: tuple[float, float] = (0.05, 0.35)
    stacked: float = 0.3

    def apply(self, rng: np.random.Generator, image: np.ndarray, interline: float) -> np.ndarray:
        measured = staff_interline(image, interline)
        if measured is None:
            return image
        marked = darker_than(image, FAINT_INK)
        covered = marked & ~thin_staff_lines(marked, measured)
        font = HERSHEY_DIGIT_FONTS[rng.integers(len(HERSHEY_DIGIT_FONTS))]
        weight = DIGIT_WEIGHTS[rng.integers(len(DIGIT_WEIGHTS))]
        density, height = rng.uniform(*self.density), rng.uniform(*self.height) * measured
        out = image.copy()
        for x, y, w, h in notehead_boxes(darker_than(image, SOLID_INK), measured):
            if rng.random() >= density:
                continue
            for centre, rows in self.digit_rows(rng, y, h, height, measured):
                coverage = scaled_to_rows(digit_glyph(int(rng.integers(1, 6)), font, weight), rows)
                right = x - int(round(rng.uniform(*self.gap) * measured))
                draw_on_paper(out, covered, coverage, int(round(centre - rows / 2)), right)
        return out

    def digit_rows(self, rng: np.random.Generator, top: int, rows: int, height: float,
                   interline: float) -> list[tuple[float, int]]:
        """(centre row, rows tall) of each digit beside a head, or a chord of heads, `rows` tall from `top`."""
        heads = int(np.clip(round(rows / interline), 1, MAX_STACKED_DIGITS))
        if heads > 1 and rng.random() < self.stacked:
            pitch = rows / heads
            return [(top + (k + 0.5) * pitch, max(1, round(min(height, 0.95 * pitch)))) for k in range(heads)]
        head = rng.integers(heads)
        centre = top + (head + 0.5) * rows / heads + rng.uniform(-0.2, 0.2) * interline
        return [(centre, max(1, round(height)))]


HERSHEY_DIGIT_FONTS = tuple(font | italic for font in (cv2.FONT_HERSHEY_SIMPLEX, cv2.FONT_HERSHEY_DUPLEX,
                                                       cv2.FONT_HERSHEY_COMPLEX, cv2.FONT_HERSHEY_TRIPLEX)
                            for italic in (0, cv2.FONT_ITALIC))
DIGIT_GLYPH_ROWS = 64
DIGIT_WEIGHTS = (5, 7, 9)  # stroke widths at DIGIT_GLYPH_ROWS: 0.08-0.14 of the digit's height
MAX_STACKED_DIGITS = 3


def draw_on_paper(image: np.ndarray, covered: np.ndarray, coverage: np.ndarray, top: int, right: int) -> None:
    """Draws coverage (0-1) in the crop's ink tone with its top right corner at (top, right), if it fits in the crop
    and nothing there is covered; what it draws is covered from then on."""
    rows, columns = coverage.shape
    box = np.s_[top:top + rows, right - columns:right]
    if top < 0 or right - columns < 0 or top + rows > image.shape[0] or covered[box].any():
        return
    ink, paper = np.percentile(image, 1), np.median(image)
    image[box] = np.minimum(image[box], paper - coverage * (paper - ink)).astype(np.uint8)
    covered[box] = True


@functools.cache
def digit_glyph(digit: int, font: int, weight: int) -> np.ndarray:
    """The digit's ink coverage (0-1), cropped to its ink, DIGIT_GLYPH_ROWS tall."""
    canvas = np.zeros((4 * DIGIT_GLYPH_ROWS, 4 * DIGIT_GLYPH_ROWS), np.uint8)
    (_, rows), _ = cv2.getTextSize(str(digit), font, 1.0, weight)
    cv2.putText(canvas, str(digit), (DIGIT_GLYPH_ROWS, 3 * DIGIT_GLYPH_ROWS), font, DIGIT_GLYPH_ROWS / rows, 255,
                weight, cv2.LINE_AA)
    ys, xs = np.nonzero(canvas)
    return scaled_to_rows(canvas[ys.min():ys.max() + 1, xs.min():xs.max() + 1] / 255.0, DIGIT_GLYPH_ROWS)


def scaled_to_rows(coverage: np.ndarray, rows: int) -> np.ndarray:
    columns = max(1, round(coverage.shape[1] * rows / coverage.shape[0]))
    return cv2.resize(coverage.astype(np.float32), (columns, rows), interpolation=cv2.INTER_AREA)


# Noteheads found as ink holding an ellipse NOTEHEAD_CORE interlines across (stems, lines, beams, flags, dots and
# accidentals are thinner), white heads' hollows filled first, in pieces NOTEHEAD_WIDTH wide (a chord's seconds
# side by side) and up to MAX_STACKED_DIGITS heads tall. Hollows are paper pieces of at most HOLLOW_AREA square
# interlines: a half or whole note's is about 0.2, a treble clef's loops larger. An ellipse fills NOTEHEAD_FILL of
# its box (about 0.75; a beam's end about 1), and a lone head, at least LONE_HEAD_HEIGHT interlines high, is
# LONE_HEAD_ASPECT times as wide as it is high (most time signature digits are narrower, beam ends and clef loops
# flatter).
# Some pieces of clefs, tempo marks' notes and filled flats still pass, by eye about one digit in eight; a digit
# there covers nothing either.
NOTEHEAD_CORE = (0.9, 0.6)
NOTEHEAD_WIDTH = (0.9, 2.6)
HOLLOW_AREA = 0.5
NOTEHEAD_FILL = (0.65, 0.88)
LONE_HEAD_HEIGHT = (0.7, 1.5)
LONE_HEAD_ASPECT = (1.1, 1.6)


def notehead_boxes(inked: np.ndarray, interline: float) -> list[tuple[int, int, int, int]]:
    """(x, y, width, height) of each notehead, or column of touching heads, in the boolean ink mask."""
    filled = filled_hollows(inked.astype(np.uint8), HOLLOW_AREA * interline * interline)
    core = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, tuple(odd_pixels(s * interline) for s in NOTEHEAD_CORE))
    _, _, stats, _ = cv2.connectedComponentsWithStats(cv2.morphologyEx(filled, cv2.MORPH_OPEN, core))
    return [(int(x), int(y), int(w), int(h)) for x, y, w, h, area in stats[1:]
            if notehead_shaped(w / interline, h / interline, area / (w * h))]


def notehead_shaped(width: float, height: float, fill: float) -> bool:
    """A piece of a head's size and shape: width and height in interlines, fill the share of its box it inks."""
    if not (NOTEHEAD_WIDTH[0] <= width <= NOTEHEAD_WIDTH[1] and height <= MAX_STACKED_DIGITS + 0.5
            and NOTEHEAD_FILL[0] <= fill <= NOTEHEAD_FILL[1]):
        return False
    lone = height <= LONE_HEAD_HEIGHT[1]
    return not lone or height >= LONE_HEAD_HEIGHT[0] and LONE_HEAD_ASPECT[0] <= width / height <= LONE_HEAD_ASPECT[1]


def filled_hollows(inked: np.ndarray, max_area: float) -> np.ndarray:
    """The ink mask with every paper piece of at most max_area pixels filled."""
    _, pieces, stats, _ = cv2.connectedComponentsWithStats(1 - inked, connectivity=4)
    small = stats[:, cv2.CC_STAT_AREA] <= max_area
    return inked | small[pieces].astype(np.uint8)


def thin_staff_lines(inked: np.ndarray, interline: float) -> np.ndarray:
    """Ink in horizontal runs at least STAFF_LINE_MIN_LENGTH interlines long and under BEAM_MIN_HEIGHT high: staff
    lines, and the flattest stretches of long slurs; not beams, ledger lines or anything upright."""
    long_rows = cv2.morphologyEx(inked.astype(np.uint8), cv2.MORPH_OPEN,
                                 np.ones((1, odd_pixels(STAFF_LINE_MIN_LENGTH * interline)), np.uint8))
    thick = cv2.morphologyEx(long_rows, cv2.MORPH_OPEN, np.ones((odd_pixels(BEAM_MIN_HEIGHT * interline), 1), np.uint8))
    return (long_rows & ~thick).astype(bool)


STAFF_LINE_MIN_LENGTH = 3
# Faint ink, as GrandStaff's grey staff lines (about 150 on paper 250, ink 10), is found FAINT_INK of the way from the
# crop's paper tone to its ink.
FAINT_INK = 0.3
SOLID_INK = 0.5
# Staff lines are found in strips STAFF_STRIP_INTERLINES wide, where a crop's slight rotation moves a line by about a
# pixel, as rows mostly inked across the strip.
STAFF_STRIP_INTERLINES = 4
STAFF_ROW_INKED = 0.6


def staff_interline(image: np.ndarray, rough: float) -> float | None:
    """The distance between the crop's staff lines, from rough (seq.data.CROP_INTERLINES' estimate, up to half the
    true one); None where no staff's worth of evenly spaced lines is found (handwriting, a warped scan)."""
    marked = darker_than(image, FAINT_INK)
    width = max(8, round(STAFF_STRIP_INTERLINES * rough))
    gaps = np.concatenate([np.diff(run_centres(marked[:, x:x + width].mean(axis=1) > STAFF_ROW_INKED))
                           for x in range(0, image.shape[1] - width + 1, width)] + [np.zeros(0)])
    plausible = gaps[(gaps >= 0.5 * rough) & (gaps <= 2.5 * rough)]
    if len(plausible) < 4:
        return None
    interline = float(np.median(plausible))
    return interline if np.sum(np.abs(plausible - interline) <= 0.1 * interline) >= 4 else None


def darker_than(image: np.ndarray, share: float) -> np.ndarray:
    """Pixels more than `share` of the way from the crop's paper tone to its ink tone."""
    ink, paper = np.percentile(image, 1), np.median(image)
    return image < paper - share * (paper - ink)


def run_centres(flags: np.ndarray) -> np.ndarray:
    """The middle index of each run of True."""
    edges = np.diff(np.concatenate([[0], flags.astype(np.int8), [0]]))
    starts, ends = np.flatnonzero(edges == 1), np.flatnonzero(edges == -1)
    return (starts + ends - 1) / 2


def fade_staff_lines(rng: np.random.Generator, image: np.ndarray, packed_masks: np.ndarray) -> np.ndarray:
    """Lighten or break staff lines (where nothing else is drawn); common in scans and photos."""
    masks = unpack_masks(packed_masks)
    staff = CHANNEL_INDEX["staff_line"]
    lines = masks[..., staff] & ~np.delete(masks, staff, axis=-1).any(-1)
    strength = np.clip(_smooth_field(rng, image.shape, 30, 1.0) + rng.uniform(-0.5, 0.8), 0, 0.9)
    out = image.astype(np.float32)
    out[lines] = out[lines] + (255 - out[lines]) * strength[lines]
    return out.astype(np.uint8)


def _bezier(p0, p1, p2, n=40):
    t = np.linspace(0, 1, n)[:, None]
    return ((1 - t) ** 2 * p0 + 2 * (1 - t) * t * p1 + t ** 2 * p2).astype(np.int32)


def pen_annotations(rng: np.random.Generator, image: np.ndarray, interline: float) -> np.ndarray:
    """Draw hand-made markup (arrows, loops, zigzags) of the kind people add on tablets.

    Labels are deliberately left unchanged: markup is not music, and the network must
    learn to see through it (Night Album.pdf has such iPad annotations).
    """
    out = image.copy()
    h, w = out.shape
    for _ in range(rng.integers(1, 4)):
        tone = int(rng.uniform(60, 180))
        thickness = max(1, int(round(interline * rng.uniform(0.05, 0.2))))
        p0 = rng.uniform([0, 0], [w, h])
        length = interline * rng.uniform(3, 15)
        angle = rng.normal(0, 0.3) + (np.pi if rng.random() < 0.5 else 0)
        p2 = p0 + length * np.array([np.cos(angle), np.sin(angle)])
        p1 = (p0 + p2) / 2 + rng.normal(0, length * 0.15, 2)
        kind = rng.integers(3)
        if kind == 2:  # zigzag / chevrons
            n = rng.integers(3, 7)
            xs = np.linspace(p0[0], p0[0] + interline * rng.uniform(1, 2), n)
            ys = p0[1] + np.arange(n) * interline * 0.45
            for y in ys:
                pts = np.array([[xs[0], y + interline * 0.3], [xs.mean(), y], [xs[-1], y + interline * 0.3]], np.int32)
                cv2.polylines(out, [pts], False, tone, thickness, cv2.LINE_AA)
            continue
        curve = _bezier(p0, p1, p2)
        cv2.polylines(out, [curve], False, tone, thickness, cv2.LINE_AA)
        if kind == 1:  # arrow head
            d = (curve[-1] - curve[-5]).astype(float)
            d /= np.linalg.norm(d) + 1e-6
            for sign in (-1, 1):
                rot = np.array([[np.cos(sign * 2.6), -np.sin(sign * 2.6)], [np.sin(sign * 2.6), np.cos(sign * 2.6)]])
                tip = curve[-1] + (rot @ d) * interline * 1.2
                cv2.line(out, tuple(int(v) for v in curve[-1]), tuple(int(v) for v in tip), tone, thickness, cv2.LINE_AA)
    return out


def capture_degradation(rng: np.random.Generator, image: np.ndarray, interline: float) -> np.ndarray:
    img = image.astype(np.float32)
    h, w = img.shape
    # Ink and paper tones, with low-frequency illumination variation.
    ink, paper = rng.uniform(0, 70), rng.uniform(170, 255)
    img = ink + (img / 255.0) * (paper - ink)
    img += _smooth_field(rng, (h, w), max(h, w) / 3, rng.uniform(0, 25))
    if rng.random() < 0.3:  # dark scan/screenshot border like in Night Album.pdf
        side = rng.integers(4)
        width = int(rng.uniform(2, interline * 2))
        sl = [np.s_[:width, :], np.s_[-width:, :], np.s_[:, :width], np.s_[:, -width:]][side]
        img[sl] = rng.uniform(0, 60)
    blur = rng.uniform(0, interline * 0.07)
    if blur > 0.3:
        img = cv2.GaussianBlur(img, (0, 0), blur)
    img += rng.standard_normal(img.shape).astype(np.float32) * rng.uniform(0, 10)
    img = np.clip(img, 0, 255).astype(np.uint8)
    if rng.random() < 0.7:
        ok, enc = cv2.imencode(".jpg", img, [cv2.IMWRITE_JPEG_QUALITY, int(rng.uniform(25, 95))])
        img = cv2.imdecode(enc, cv2.IMREAD_GRAYSCALE)
    return img


def augment(rng: np.random.Generator, image: np.ndarray, masks: np.ndarray, interline: float, handwritten_font: bool):
    """image: (H, W) uint8; masks: packed (H, W, P) uint8. Returns augmented copies."""
    handwriting = handwritten_font or rng.random() < 0.25
    if handwriting:
        image, masks = elastic(rng, image, masks, interline)
        image = stroke_weight(rng, image, interline)
    elif rng.random() < 0.3:
        image = stroke_weight(rng, image, interline)
    if rng.random() < 0.5:
        image, masks = perspective(rng, image, masks)
    if rng.random() < 0.3:
        image = fade_staff_lines(rng, image, masks)
    if rng.random() < 0.3:
        image = pen_annotations(rng, image, interline)
    if rng.random() < 0.9:
        image = capture_degradation(rng, image, interline)
    return image, masks
