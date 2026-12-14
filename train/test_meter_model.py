"""Tests for seq.meter_model: the meter chain, the signature channel, the per-system threshold rule, the carry across
pages, and the whole decision on the published reader's parameters. Run from train/:
python -m unittest test_meter_model"""
from __future__ import annotations

import itertools
import math
import unittest
from fractions import Fraction
from pathlib import Path
from unittest import mock

import numpy as np

from seq.meter_model import chain, page
from seq.meter_model.fit import signature_channel
from seq.meter_model.meters import Meter, written_meter
from seq.meter_model.page import (MeterTally, PageDecision, PagesInOrder, SystemMeter, follows_on, page_decision,
                                  signature_emission, system_meter)
from seq.meter_model.params import MeterParams

PUBLISHED = Path(__file__).resolve().parent / "seq/meter_model/params/l_system_mix1207_100k"


def brute_force(log_init, log_trans, emit):
    """Every path's joint log probability, by enumeration."""
    steps, states = emit.shape
    out = {}
    for path in itertools.product(range(states), repeat=steps):
        lp = log_init[path[0]] + emit[0, path[0]]
        for b in range(1, steps):
            lp += log_trans[b][path[b - 1], path[b]] + emit[b, path[b]]
        out[path] = lp
    return out


class Chain(unittest.TestCase):
    def setUp(self):
        rng = np.random.default_rng(0)
        self.init = np.log(np.array([0.5, 0.3, 0.2]))
        prior = np.log(np.array([0.6, 0.3, 0.1]))
        self.trans = [None] + [chain.transitions(prior, signature_read=b == 2) for b in range(1, 4)]
        self.emit = np.log(rng.uniform(0.05, 1.0, (4, 3)))

    def test_transitions_are_distributions(self):
        for t in self.trans[1:]:
            self.assertTrue(np.allclose(np.exp(t).sum(1), 1))
        self.assertAlmostEqual(math.exp(self.trans[1][0, 0]), 1 - chain.EPSILON)
        self.assertAlmostEqual(math.exp(self.trans[2][0, 0]), 1 - chain.CHANGE_AT_SIGNATURE)

    def test_posteriors_viterbi_and_evidence_match_enumeration(self):
        joint = brute_force(self.init, self.trans, self.emit)
        total = np.logaddexp.reduce(list(joint.values()))
        expected = np.zeros(self.emit.shape)
        for path, lp in joint.items():
            for b, s in enumerate(path):
                expected[b, s] += math.exp(lp - total)
        self.assertTrue(np.allclose(chain.posteriors(self.init, self.trans, self.emit), expected))
        self.assertEqual(tuple(chain.viterbi(self.init, self.trans, self.emit)), max(joint, key=joint.get))
        self.assertAlmostEqual(chain.log_evidence(self.init, self.trans, self.emit), total)


class SignatureChannel(unittest.TestCase):
    STATES = [Meter(Fraction(3), False), Meter(Fraction(4), False), Meter(Fraction(3), True)]

    def test_emission(self):
        prior = np.log(np.array([0.3, 0.6, 0.1]))
        e = signature_emission(self.STATES, self.STATES[1], 0.01, prior)
        self.assertAlmostEqual(e[1], math.log(0.99))
        self.assertAlmostEqual(e[0], math.log(0.01 * 0.6 / 0.7))   # a misread drawn from the prior, as chain does
        obeyed = signature_emission(self.STATES, self.STATES[1], None, prior)
        self.assertEqual(list(np.isinf(obeyed)), [True, False, True])

    def test_compound_class(self):
        self.assertEqual(written_meter("measure beats:6 beat-type:8".split()), Meter(Fraction(3), True))
        self.assertEqual(written_meter("measure beats:3 beat-type:4".split()), Meter(Fraction(3), False))

    def test_fitted_rate(self):
        label = "measure beats:3 beat-type:4 measure measure beats:4 beat-type:4"
        right = "measure beats:3 beat-type:4 measure measure beats:4 beat-type:4"
        misread = "measure beats:3 beat-type:4 measure measure beats:2 beat-type:4"
        rows = [("1", "clean", "1/0", label, right), ("1", "aug", "1/0", label, misread),
                ("1", "clean", "1/0h", label, misread),   # an all-hidden second drawing: left out
                ("1", "clean", "1/1", label, "measure")]   # another number of measures: not counted
        result = signature_channel(rows)
        self.assertEqual((result["misread"], result["signatures read (right or misread)"]), (1, 4))
        self.assertAlmostEqual(result["error (smoothed)"], (1 + 0.01 * 100) / (4 + 100))


class ThresholdRule(unittest.TestCase):
    FOUR, FIVE = Fraction(4), Fraction(5)

    def test_replaced_only_where_sure_and_different(self):
        sure = [{"4": 0.99995}, {"4": 1.0}]
        decided = system_meter([self.FIVE] * 2, [self.FOUR] * 2, sure)
        self.assertEqual(decided.bars, [self.FOUR] * 2)
        self.assertTrue(decided.replaced)
        unsure = system_meter([self.FIVE] * 2, [self.FOUR] * 2, [{"4": 0.9997}, {"4": 1.0}])
        self.assertIsNone(unsure.bars)
        self.assertTrue(unsure.kept_below_threshold)
        same = system_meter([self.FOUR] * 2, [self.FOUR] * 2, sure)
        self.assertFalse(same.replaced or same.kept_below_threshold)

    def test_path_bars_kept_measure_by_measure(self):
        path = [self.FOUR, self.FOUR, Fraction(3)]
        decided = system_meter([self.FIVE] * 3, path, [{"4": 1.0}, {"4": 1.0}, {"4": 0.9999, "3": 1e-4}])
        self.assertEqual(decided.bars, path)


class Carry(unittest.TestCase):
    def test_follows_on(self):
        self.assertTrue(follows_on("Op.38__005", "Op.38__006"))
        self.assertTrue(follows_on("095", "096"))
        self.assertFalse(follows_on("095", "097"))
        self.assertFalse(follows_on("Op.38__006", "Op.85__007"))
        self.assertFalse(follows_on(None, "001"))

    def test_carried_to_the_following_page_only(self):
        seen = []

        def decision(params, systems, carried, bar_before):
            seen.append(carried)
            return PageDecision([SystemMeter("4", "4", 1.0, None)] * len(systems), {"ended on": len(seen)})
        pages, tally = PagesInOrder(params=None), MeterTally()
        with mock.patch.object(page, "page_decision", decision):
            for name in ("010", "011", "013", "014"):
                pages.bars(name, ["measure"], tally)
        self.assertEqual(seen, [None, {"ended on": 1}, None, {"ended on": 3}])

    def test_failed_page_keeps_today_and_resets_the_carry(self):
        seen = []

        def decision(params, systems, carried, bar_before):
            seen.append(carried)
            if len(seen) == 1:
                raise ValueError("unreadable")
            return PageDecision([SystemMeter("5", "4", 1.0, [Fraction(4)])], {})
        pages, tally = PagesInOrder(params=None), MeterTally()
        with mock.patch.object(page, "page_decision", decision), mock.patch("builtins.print"):
            self.assertEqual(pages.bars("001", ["measure", "measure"], tally), [None, None])
            self.assertEqual(pages.bars("002", ["measure"], tally), [[Fraction(4)]])
        self.assertEqual(seen, [None, None])
        self.assertEqual((tally["failed"], tally["replaced"]), (1, 1))


@unittest.skipUnless(PUBLISHED.is_dir(), "the published reader's parameters are not here")
class PublishedParameters(unittest.TestCase):
    """The whole decision on the published reader's parameters, on three systems of eight bars of three quarters."""
    BAR = "measure {sig}clef:G2 staff:1 E4 voice:1 quarter stem:up staff:1 F4 quarter stem:up staff:1 G4 quarter stem:up staff:1"

    def setUp(self):
        self.params = MeterParams.load(PUBLISHED)

    def system(self, sig: str) -> str:
        return " ".join([self.BAR.format(sig=sig)] + [self.BAR.format(sig="")] * 7)

    def test_printed_meter_kept(self):
        decided = page_decision(self.params, [self.system("key:fifths:0 time beats:3 beat-type:4 ")] * 3)
        self.assertEqual([s.chain for s in decided.systems], ["3"] * 3)
        self.assertEqual(decided.bars, [None] * 3)


if __name__ == "__main__":
    unittest.main()
