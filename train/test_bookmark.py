"""Tests for the bookmark (seq.bookmark, seq.model, seq.places, seq.teach_bookmark) and its loading (seq_predict).
Run from train/: python -m unittest test_bookmark"""
from __future__ import annotations

import logging
import math
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import torch

from seq import model as model_module
from seq.bookmark import WAVES, PlaceHint, column_waves
from seq.model import Seq2Seq, decoder_layer
from seq.note_mask import decode_layers
from seq.places import places_of
from seq.teach_bookmark import BookmarkTeaching, OFFSET_REACH, offset_numbers
from seq.vocab import BOS, PAD

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "eval"))
from seq_predict import load_model  # noqa: E402

VOCAB, HEIGHT, WIDTH = 30, 64, 320
OPTIONS = dict(dim=32, heads=4, decoder_layers=4, max_tokens=40, height=HEIGHT)


def plain_and_bookmarked(hinting: bool, **options) -> tuple[Seq2Seq, Seq2Seq]:
    """A plain model and the same weights with the bookmark; hinting: its hints made non-zero, as after training."""
    torch.manual_seed(0)
    plain = Seq2Seq(VOCAB, **OPTIONS, **options).eval()
    model = Seq2Seq(VOCAB, **OPTIONS, **options)
    model.enable_bookmark()
    model.load_state_dict(plain.state_dict(), strict=False)
    if hinting:
        for hint in model.bookmark.hints:
            torch.nn.init.normal_(hint.preference.weight, std=0.3)
    return plain, model.eval()


class Bookmark(unittest.TestCase):
    def setUp(self):
        torch.manual_seed(1)
        self.images, self.widths = torch.rand(2, 1, HEIGHT, WIDTH), torch.tensor([WIDTH, WIDTH // 2])
        self.images[1, :, :, WIDTH // 2:] = 0
        self.tokens = torch.randint(4, VOCAB, (2, 12))
        self.tokens[:, 0] = BOS

    def encoded(self, model):
        return model.encode(self.images, self.widths)

    @torch.no_grad()
    def test_plain_decode_is_the_embedding_and_pytorchs_decoder(self):
        """The default path, every checkpoint without the bookmark: exactly as before the bookmark was built."""
        plain, _ = plain_and_bookmarked(hinting=False)
        memory, padding = self.encoded(plain)
        n = self.tokens.shape[1]
        x = plain.token_embedding(self.tokens) + plain.position_embedding(torch.arange(n))[None]
        x = plain.decoder(x, memory, tgt_mask=torch.triu(torch.ones(n, n, dtype=torch.bool), 1),
                          tgt_key_padding_mask=self.tokens == PAD, memory_key_padding_mask=padding, tgt_is_causal=True)
        self.assertTrue(torch.equal(plain.decode(self.tokens, memory, padding), plain.out(plain.norm(x))))

    @torch.no_grad()
    def test_layer_by_layer_is_pytorchs_decoder(self):
        for rotary in (False, True):
            plain, _ = plain_and_bookmarked(hinting=False, rotary_decoder=rotary)
            memory, padding = self.encoded(plain)
            x = plain.decoder_input(self.tokens)
            for layer in plain.decoder.layers:
                x = decoder_layer(layer, x, self.tokens, lambda layer, q: layer._mha_block(q, memory, None, padding))
            torch.testing.assert_close(plain.out(plain.norm(x)), plain.decode(self.tokens, memory, padding),
                                       atol=1e-5, rtol=1e-5)

    @torch.no_grad()
    def test_at_zero_it_reads_as_the_plain_reader(self):
        plain, model = plain_and_bookmarked(hinting=False)
        memory, padding = self.encoded(plain)
        anywhere = torch.randn(2, 12, WAVES)
        torch.testing.assert_close(model.decode_bookmarked(self.tokens, memory, padding, anywhere)[0],
                                   plain.decode(self.tokens, memory, padding), atol=1e-5, rtol=1e-5)
        self.assertEqual(model.generate(self.images, self.widths, max_tokens=14),
                         plain.generate(self.images, self.widths, max_tokens=14))

    @torch.no_grad()
    def test_a_word_sees_only_the_words_before_it(self):
        _, model = plain_and_bookmarked(hinting=True)
        memory, padding = self.encoded(model)
        other = self.tokens.clone()
        other[:, 7] = (other[:, 7] - 4 + 5) % (VOCAB - 4) + 4
        a, b = (model.settled_bookmarks(t, memory, padding) for t in (self.tokens, other))
        torch.testing.assert_close(a[:, :8], b[:, :8])
        self.assertGreater((a[:, 8:] - b[:, 8:]).abs().max().item(), 1e-3)
        self.assertEqual(a[:, 0].abs().max().item(), 0)
        torch.testing.assert_close(model.decode(self.tokens, memory, padding)[:, :7], model.decode(other, memory, padding)[:, :7])

    @torch.no_grad()
    def test_reading_word_by_word_is_reading_the_text_whole(self):
        """What a reader that keeps each word's keys (a cached or C++ reader) computes: one word a step, each new word's
        bookmark the place the word before left. Greedy reading gives the same words, and scoring them whole (the
        reader's choice) settles on the same bookmarks and the same choices."""
        _, model = plain_and_bookmarked(hinting=True)
        memory, padding = self.encoded(model)
        read = model.generate(self.images, self.widths, max_tokens=16)
        tokens = torch.tensor([[BOS] + r for r in read])
        bookmarks = torch.zeros(2, 1, WAVES)
        for t in range(1, tokens.shape[1]):
            logits, places = model.decode_bookmarked(tokens[:, :t], memory, padding, bookmarks)
            self.assertEqual(logits[:, -1].argmax(-1).tolist(), tokens[:, t].tolist())
            bookmarks = torch.cat([bookmarks, model.bookmark.marks(places[:, -1:])], 1)
        with mock.patch.object(model_module, "SETTLED", 1e-7):
            settled = model.settled_bookmarks(tokens, memory, padding)
        torch.testing.assert_close(settled, bookmarks, atol=1e-5, rtol=1e-5)
        whole = model.decode(tokens, memory, padding)
        self.assertTrue(torch.equal(whole[:, :-1].argmax(-1), tokens[:, 1:]))

    @torch.no_grad()
    def test_batched_reads_as_alone(self):
        _, model = plain_and_bookmarked(hinting=True)
        memory, padding = self.encoded(model)
        together = model._generate_from(memory, padding, 16, None)
        narrow = memory[1:].unflatten(1, (model.bookmark.place_head.rows, -1))[:, :, :WIDTH // 2 // 16].flatten(1, 2)
        alone = model._generate_from(narrow, torch.zeros(1, narrow.shape[1], dtype=torch.bool), 16, None)
        self.assertEqual([t for t in together[1] if t != PAD], [t for t in alone[0] if t != PAD])

    @torch.no_grad()
    def test_padding_changes_nothing(self):
        _, model = plain_and_bookmarked(hinting=True)
        memory, padding = self.encoded(model)
        longer = torch.cat([self.tokens, torch.full((2, 5), PAD)], 1)
        torch.testing.assert_close(model.decode(longer, memory, padding)[:, :12], model.decode(self.tokens, memory, padding),
                                   atol=1e-4, rtol=1e-4)
        places = model.placed(self.tokens, memory, padding, torch.zeros(2, 12, WAVES))[1]
        self.assertEqual(places[1, :, WIDTH // 2 // 16:].exp().max().item(), 0)

    def test_unsettled_bookmarks_are_counted_and_logged(self):
        _, model = plain_and_bookmarked(hinting=True)
        memory, padding = self.encoded(model)
        with mock.patch.object(model_module, "MOST_SETTLING_PASSES", 2), mock.patch.object(model_module, "SETTLED", 1e-9), \
                self.assertLogs("seq.model", logging.WARNING):
            model.settled_bookmarks(self.tokens, memory, padding)
        self.assertEqual(model.bookmark.unsettled, 1)
        model.settled_bookmarks(self.tokens[:, :3], memory, padding)   # 2 passes are exact for 3 words
        self.assertEqual(model.bookmark.unsettled, 1)

    def test_training_gives_every_weight_a_finite_gradient(self):
        _, model = plain_and_bookmarked(hinting=True)
        model.train()
        memory, padding = self.encoded(model)
        places = torch.full((2, 12), math.nan)
        places[0, 3:] = 0.4
        teaching = BookmarkTeaching(withheld=0.15, offset_share=1.0, generator=torch.Generator().manual_seed(0))
        for _ in range(4):
            logits, loss = teaching.decode(model, self.tokens, memory, padding, places, self.widths)
            (logits.logsumexp(-1).mean() + loss).backward(retain_graph=True)
        self.assertGreater(loss.item(), 0)
        bad = [n for n, w in model.named_parameters() if w.grad is None or not w.grad.isfinite().all()]
        self.assertEqual(bad, [])
        self.assertTrue(all(w.grad.abs().max() > 0 for w in model.bookmark.parameters()))

    @torch.no_grad()
    def test_a_withheld_crop_has_no_bookmark_and_its_own_numbers(self):
        _, model = plain_and_bookmarked(hinting=True)
        memory, padding = self.encoded(model)
        places = torch.full((2, 12), 0.3)
        teaching = BookmarkTeaching(withheld=1.0, offset_share=1.0, generator=torch.Generator().manual_seed(0))
        logits, _ = teaching.decode(model, self.tokens, memory, padding, places, self.widths)
        expected, _ = model.decode_bookmarked(self.tokens[:, :-1], memory, padding, torch.zeros(2, 11, WAVES))
        torch.testing.assert_close(logits, expected)

    def test_offset_numbers(self):
        tokens = torch.ones(3, 6, dtype=torch.long)
        numbers = offset_numbers(tokens, torch.tensor([True, False, True]), 40, torch.Generator().manual_seed(0))
        self.assertEqual(numbers[1].tolist(), list(range(6)))
        for row in (0, 2):
            offset = numbers[row, 1] - 1
            self.assertTrue(0 <= offset <= OFFSET_REACH)
            self.assertEqual(numbers[row, 0].item(), 0)
            self.assertEqual(numbers[row, 1:].tolist(), [min(39, n + int(offset)) for n in range(1, 6)])
        drawn = offset_numbers(torch.ones(2000, 2, dtype=torch.long), torch.ones(2000, dtype=torch.bool), 1024,
                               torch.Generator().manual_seed(0))[:, 1] - 1
        self.assertEqual((drawn.min().item(), drawn.max().item()), (0, OFFSET_REACH))

    def test_hint_depends_on_distance_alone(self):
        hint = PlaceHint(32, 4)
        torch.nn.init.normal_(hint.preference.weight)
        x = torch.randn(1, 1, 32).expand(1, 2, 32)
        places = torch.tensor([20.0, 50.0])
        h = hint(x, column_waves(places)[None])
        near = torch.arange(-8, 9)
        scores = [h[0, :, i] @ column_waves(places[i] + near).T for i in (0, 1)]
        torch.testing.assert_close(scores[0], scores[1], atol=1e-3, rtol=1e-3)

    def test_places(self):
        words = "<bos> measure C4 quarter backup rest half E4 G4".split()
        nan = math.nan
        self.assertEqual(str(places_of(words, [0.2, nan, 0.5, 0.6])), str([nan, nan, 0.2, 0.2, 0.2, nan, nan, 0.5, 0.6]))
        with self.assertRaises(ValueError):
            places_of(words, [0.2, 0.3])

    def test_unbuilt_paths_refuse(self):
        _, model = plain_and_bookmarked(hinting=True)
        with self.assertRaisesRegex(NotImplementedError, "beam"):
            model.generate(self.images, self.widths, max_tokens=8, beam=2)
        memory, padding = self.encoded(model)
        with self.assertRaises(NotImplementedError):
            decode_layers(model, self.tokens, memory, padding)
        interline = Seq2Seq(VOCAB, **OPTIONS, interline_scaled=True)
        with self.assertRaises(ValueError):
            interline.enable_bookmark()

    def test_checkpoints_load_with_and_without_the_bookmark(self):
        plain, model = plain_and_bookmarked(hinting=True)
        args = {"max_tokens": 40, "height": HEIGHT, "dim": 32, "heads": 4, "decoder_layers": 4}
        with tempfile.TemporaryDirectory() as tmp:
            for weights, extra in ((plain, {}), (model, {"bookmark": True})):
                path = Path(tmp) / "checkpoint.pt"
                torch.save({"model": weights.state_dict(), "args": args | extra}, path)
                loaded = load_model(path, torch.device("cpu"))
                self.assertEqual(loaded.bookmark is None, not extra)
                self.assertEqual(loaded.generate(self.images, self.widths, max_tokens=10),
                                 weights.generate(self.images, self.widths, max_tokens=10))


if __name__ == "__main__":
    unittest.main()
