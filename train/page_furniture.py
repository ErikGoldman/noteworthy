"""Page furniture, a training augmentation for the learned crop (train_crop.py --furniture): printed ink that belongs
to no system, drawn on the training page next to its first and last systems and labelled as nobody's:
  - a footer line under the last system: plate numbers and publisher lines ("Edition Peters. 6990.", "A.C. 36703");
  - a page number or a running header over the first system;
  - a margin line beside the music: the dark edge of a scanned page, in one piece or broken.
Verovio's pages have no footer at all (0 of 1,998 sampled pages has ink under the last system that is not the
system's), and their headers are titles, not bold digits, so the network gives a dev page's footer, page number and
edge line to the nearest system (Problem Review "the learned crop E still crops 27% of edges wrong", cause 3.4).

Text is drawn with OpenCV's built-in Hershey fonts, so the pages need no font files and stay reproducible. Furniture
is placed only where the page has no ink within MARGIN interlines of it, so no system's mark is covered or touched;
pages are grown with paper when the furniture would fall off them.
"""
from __future__ import annotations

from dataclasses import dataclass

import cv2
import numpy as np

from render_crop_masks import OTHER

MARGIN = 0.5               # interlines of clear paper around each piece of furniture
FOOTER_GAP = (3.0, 9.0)    # interlines from the last system's bottom line to the footer's top (dev: 3.8-8.1)
NUMBER_GAP = (2.5, 9.0)    # interlines from the first system's top line to a page number's bottom (dev: 3.4-8.5)
TEXT_HEIGHT = (0.6, 1.6)   # interlines, a capital's height (dev footers 0.6-1.3, page numbers 0.9-2.0)
EDGE_LINE_OFFSET = (0.5, 8.0)  # interlines past the staves' left or right end
TRIES = 8
FONTS = (cv2.FONT_HERSHEY_COMPLEX, cv2.FONT_HERSHEY_TRIPLEX, cv2.FONT_HERSHEY_SIMPLEX, cv2.FONT_HERSHEY_DUPLEX)
WORDS = ("Edition Peters", "Edition", "Stich und Druck", "Imp.", "Paris", "Leipzig", "Copyright", "by", "Lemoine",
         "Schott", "Breitkopf & Hartel", "S.A.K.", "A.C.", "B.&H.", "Nr.", "E.P.", "Printed in Germany")


def random_text(rng: np.random.Generator, kind: str) -> str:
    plate = str(int(rng.integers(10, 99999)))
    if kind == "number":
        return str(int(rng.integers(1, 400)))
    if kind == "header":
        return " ".join(rng.choice(WORDS) for _ in range(int(rng.integers(1, 4))))
    form = int(rng.integers(4))
    return [plate, f"{rng.choice(WORDS)} {plate}", f"{rng.choice(WORDS)}. {plate}.",
            f"{rng.choice(WORDS)} {rng.choice(WORDS)} {plate}"][form]


def text_ink(rng: np.random.Generator, text: str, interline: float, bold: bool) -> np.ndarray:
    """The text's ink, tightly cropped; its capital height drawn from TEXT_HEIGHT."""
    font = FONTS[int(rng.integers(len(FONTS)))]
    height = rng.uniform(*TEXT_HEIGHT) * interline
    scale = height / cv2.getTextSize("8", font, 1.0, 1)[0][1]
    thickness = max(1, int(round(height / (5 if bold else 9))))
    (w, h), base = cv2.getTextSize(text, font, scale, thickness)
    canvas = np.zeros((h + base + 2 * thickness + 2, w + 2 * thickness + 2), np.uint8)
    cv2.putText(canvas, text, (thickness + 1, h + thickness + 1), font, scale, 255, thickness, cv2.LINE_AA)
    ink = canvas > 100
    rows, cols = np.nonzero(ink.any(axis=1))[0], np.nonzero(ink.any(axis=0))[0]
    return ink[rows[0]:rows[-1] + 1, cols[0]:cols[-1] + 1] if len(rows) else ink


def edge_line_ink(rng: np.random.Generator, height: int, interline: float) -> np.ndarray:
    """A dark, near-vertical line `height` rows long, in 1-4 pieces with gaps between them."""
    thickness = max(1, int(round(rng.uniform(0.15, 1.2) * interline)))
    drift = int(round(rng.uniform(-0.01, 0.01) * height))
    canvas = np.zeros((height, thickness + abs(drift) + 2), np.uint8)
    x0 = 1 + max(0, -drift)
    cv2.line(canvas, (x0, 0), (x0 + drift, height - 1), 255, thickness)
    for _ in range(int(rng.integers(0, 4))):
        start = int(rng.integers(0, height))
        canvas[start:start + int(rng.uniform(0.5, 4) * interline)] = 0
    return canvas > 0


@dataclass
class Page:
    page: np.ndarray
    owner: np.ndarray
    bands: list[tuple[int, int]]

    def grown(self, top: int, bottom: int) -> "Page":
        """The page with `top` and `bottom` rows of paper added."""
        if top <= 0 and bottom <= 0:
            return self
        top, bottom = max(0, top), max(0, bottom)
        page = np.pad(self.page, ((top, bottom), (0, 0)), constant_values=255)
        owner = np.pad(self.owner, ((top, bottom), (0, 0)), constant_values=0)
        return Page(page, owner, [(t + top, b + top) for t, b in self.bands])

    def clear(self, y: int, x: int, ink: np.ndarray, margin: int) -> bool:
        h, w = ink.shape
        if y < 0 or x < 0 or y + h > self.page.shape[0] or x + w > self.page.shape[1]:
            return False
        return not (self.owner[max(0, y - margin):y + h + margin, max(0, x - margin):x + w + margin] != 0).any()

    def draw(self, y: int, x: int, ink: np.ndarray, rng: np.random.Generator) -> None:
        h, w = ink.shape
        tone = int(rng.integers(0, 90))
        self.page[y:y + h, x:x + w][ink] = np.minimum(self.page[y:y + h, x:x + w][ink], tone)
        self.owner[y:y + h, x:x + w][ink] = OTHER


def music_columns(owner: np.ndarray) -> tuple[int, int]:
    """First and last column holding any system's ink."""
    cols = np.nonzero(((owner != 0) & (owner != OTHER)).any(axis=0))[0]
    return (int(cols[0]), int(cols[-1])) if len(cols) else (0, owner.shape[1] - 1)


def place_text(rng: np.random.Generator, p: Page, ink: np.ndarray, rows: tuple[int, int], interline: float) -> Page:
    """`ink` drawn at a random clear spot with its top row in `rows` (page rows, may lie off the page)."""
    margin = int(round(MARGIN * interline))
    added = max(0, margin - rows[0])
    p = p.grown(added, rows[1] + ink.shape[0] + margin - p.page.shape[0])
    left, right = music_columns(p.owner)
    for _ in range(TRIES):
        y = added + int(rng.integers(rows[0], rows[1] + 1))
        x = int(rng.choice([left, (left + right - ink.shape[1]) // 2, right - ink.shape[1]]))
        if p.clear(y, x, ink, margin):
            p.draw(y, x, ink, rng)
            return p
    return p


def place_edge_line(rng: np.random.Generator, p: Page, interline: float) -> Page:
    left, right = music_columns(p.owner)
    offset = int(round(rng.uniform(*EDGE_LINE_OFFSET) * interline))
    ink = edge_line_ink(rng, p.page.shape[0], interline)
    x = left - offset - ink.shape[1] if rng.random() < 0.5 else right + offset
    if x >= 1 and x + ink.shape[1] < p.page.shape[1] - 1 and p.clear(0, x, ink, 1):
        p.draw(0, x, ink, rng)
    return p


def with_furniture(rng: np.random.Generator, page: np.ndarray, owner: np.ndarray, bands: list[tuple[int, int]],
                   interline: float) -> tuple[np.ndarray, np.ndarray, list[tuple[int, int]]]:
    """The page with a footer, a page number or header, and a margin line, each with probability 1/2."""
    p = Page(page.copy(), owner.copy(), list(bands))
    if rng.random() < 0.5:
        bottom = max(b for _, b in p.bands)
        ink = text_ink(rng, random_text(rng, "footer"), interline, bold=False)
        p = place_text(rng, p, ink, (bottom + int(FOOTER_GAP[0] * interline), bottom + int(FOOTER_GAP[1] * interline)),
                       interline)
    if rng.random() < 0.5:
        kind = "number" if rng.random() < 0.7 else "header"
        ink = text_ink(rng, random_text(rng, kind), interline, bold=kind == "number")
        top = min(t for t, _ in p.bands)
        p = place_text(rng, p, ink, (top - int(NUMBER_GAP[1] * interline) - ink.shape[0],
                                     top - int(NUMBER_GAP[0] * interline) - ink.shape[0]), interline)
    if rng.random() < 0.5:
        p = place_edge_line(rng, p, interline)
    return p.page, p.owner, p.bands


@dataclass(frozen=True)
class Furniture:
    """train_crop.py's hook: furniture on a share `chance` of training pages."""
    chance: float
    interline: float

    def __call__(self, rng, path, page, owner, bands, k):
        if rng.random() >= self.chance:
            return page, owner, bands
        return with_furniture(rng, page, owner, bands, self.interline)
