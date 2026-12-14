"""Tests for seq.cached_greedy: the same tokens as Seq2Seq.generate's greedy decoding. Run from train/:
python -m unittest test_cached_greedy"""
from __future__ import annotations

import unittest

import torch

from seq.cached_greedy import greedy_tokens, supports
from seq.model import Seq2Seq


def small_model(**kwargs) -> Seq2Seq:
    torch.manual_seed(0)
    return Seq2Seq(40, dim=32, encoder_layers=1, decoder_layers=2, heads=4, max_tokens=24, height=64, **kwargs).eval()


def varied_model() -> Seq2Seq:
    model = small_model()
    with torch.no_grad():   # at its initial scale every step writes the same token; this varies them
        model.position_embedding.weight.mul_(4)
    return model


class SameAsGenerate(unittest.TestCase):
    def test_tokens(self):
        model = varied_model()
        torch.manual_seed(1)
        images, widths = torch.rand(3, 1, 64, 160), torch.tensor([160, 128, 96])
        tokens = model.generate(images, widths)
        self.assertGreater(min(len(set(t)) for t in tokens), 5)
        self.assertNotEqual(tokens[0], tokens[2])
        self.assertEqual(greedy_tokens(model, images, widths), tokens)

    def test_refuses_another_decoder(self):
        model = small_model(rotary_decoder=True)
        self.assertFalse(supports(model))
        with self.assertRaises(ValueError):
            greedy_tokens(model, torch.rand(1, 1, 64, 96), torch.tensor([96]))


if __name__ == "__main__":
    unittest.main()
