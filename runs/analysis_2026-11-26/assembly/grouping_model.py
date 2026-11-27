"""The grouping model (2026-11-26): which drawn events of a bar sound together. A transformer encoder over all the bar's events (both staves;
each event's features, grouping_data.FEATURES), then for every pair a score from the two events' states and their x gap: P(same moment).
Two more heads: for every pair, P(same voice); for every event, its onset in the bar (classes of 1/grid of a quarter: grouping_data.GRID
when trained, grid_of when read).
Trained with binary cross-entropy on all pairs and cross-entropy on onsets. Evaluated on dev: pair accuracy, and bars whose grouping (connected events above 0.5) is exact.
usage: grouping_model.py TRAIN.pt DEV.pt OUT.pt [--epochs N] [--layers N] [--dim N] [--jitter]"""
import argparse, math, random
import torch
import torch.nn as nn
import torch.nn.functional as F
from grouping_data import FEATURES, MAX_ONSET


class Grouper(nn.Module):
    def __init__(self, dim=128, layers=4, heads=4, features=len(FEATURES), onsets=MAX_ONSET):
        super().__init__()
        self.features = features  # FEATURES only grows at its end: a model reads the first `features` it was trained on
        self.inp = nn.Sequential(nn.Linear(features, dim), nn.GELU(), nn.Linear(dim, dim))
        self.xfreq = nn.Parameter(torch.randn(dim // 2) * 30, requires_grad=False)  # Fourier features of the x in the crop
        layer = nn.TransformerEncoderLayer(dim, heads, 4 * dim, 0.1, batch_first=True, norm_first=True)
        self.enc = nn.TransformerEncoder(layer, layers)
        self.pair = nn.Sequential(nn.Linear(2 * dim + 3, dim), nn.GELU(), nn.Linear(dim, 2))  # same moment, same voice
        self.onset = nn.Linear(dim, onsets)  # MAX_BEATS quarters' onset classes at the grid it was trained on (grouping_data.grid_of)
        self.rank = nn.Linear(dim, 3)  # the event's voice's place among its staff's voices (as the file numbers them): first, second, third or more

    def forward(self, x, pad):
        x = x[..., :self.features]
        xs = x[..., 1:2] / 10  # x in the crop
        h = self.inp(x) + torch.cat([torch.sin(xs * self.xfreq), torch.cos(xs * self.xfreq)], -1)
        h = self.enc(h, src_key_padding_mask=pad)
        n = h.shape[1]
        hi, hj = h[:, :, None].expand(-1, -1, n, -1), h[:, None].expand(-1, n, -1, -1)
        dx = (x[:, :, None, 1] - x[:, None, :, 1])[..., None]
        feats = torch.cat([hi, hj, dx, dx.abs(), (dx.abs() < 0.03).float()], -1)
        pair = self.pair(feats)
        return pair[..., 0], pair[..., 1], self.onset(h), self.rank(h)


def load_grouper(path, dim, layers, device) -> Grouper:
    """A saved model, with as many input features and onset classes as it was trained on."""
    state = torch.load(path)
    model = Grouper(dim, layers, features=state["inp.0.weight"].shape[1], onsets=state["onset.weight"].shape[0]).to(device)
    model.load_state_dict(state)
    return model.eval()


def jittered(x: torch.Tensor, sigma: float) -> torch.Tensor:
    """A bar's features with every event's x moved by Gaussian noise of sigma (share of the crop's width), the features made from x recomputed."""
    x = x.clone()
    xs = x[:, 1] / 10 + torch.randn(len(x)) * sigma
    span = max(float(xs.max() - xs.min()), 1e-3)
    x[:, 0] = (xs - xs.min()) / span; x[:, 1] = xs * 10
    x[1:, 2] = (xs[1:] - xs[:-1]) * 100; x[:-1, 3] = (xs[1:] - xs[:-1]) * 100
    return x


JITTERS = (0.0, 0.0005, 0.001, 0.002)


def batches(bars, size, shuffle, jitter=False):
    order = list(range(len(bars)))
    if shuffle:
        random.shuffle(order)
    for i in range(0, len(order), size):
        chunk = [bars[k] for k in order[i:i + size]]
        n = max(len(b["x"]) for b in chunk)
        x = torch.zeros(len(chunk), n, len(FEATURES)); same = torch.zeros(len(chunk), n, n); valid = torch.zeros(len(chunk), n, n, dtype=torch.bool)
        voice = torch.zeros(len(chunk), n, n); onset = torch.full((len(chunk), n), -100, dtype=torch.long)
        rank = torch.full((len(chunk), n), -100, dtype=torch.long)
        pad = torch.ones(len(chunk), n, dtype=torch.bool)
        for k, b in enumerate(chunk):
            m = len(b["x"]); x[k, :m] = jittered(b["x"], random.choice(JITTERS)) if jitter else b["x"]; same[k, :m, :m] = b["same"].float(); pad[k, :m] = False
            valid[k, :m, :m] = ~torch.eye(m, dtype=torch.bool)
            voice[k, :m, :m] = b["voice"].float(); onset[k, :m] = b["onset"]; rank[k, :m] = b["rank"]
        yield chunk, x, same, valid, pad, voice, onset, rank


def groups(prob, m):
    """Connected events above 0.5."""
    parent = list(range(m))
    def find(a):
        while parent[a] != a:
            parent[a] = parent[parent[a]]; a = parent[a]
        return a
    for i in range(m):
        for j in range(i + 1, m):
            if prob[i, j] > 0.5:
                parent[find(i)] = find(j)
    return [find(i) for i in range(m)]


def evaluate(model, bars, device):
    model.eval(); right = pairs = exact = exact_multi = multi = 0
    with torch.no_grad():
        for chunk, x, same, valid, pad, voice, onset, rank in batches(bars, 64, False):
            prob = torch.sigmoid(model(x.to(device), pad.to(device))[0]).cpu()
            prob = (prob + prob.transpose(1, 2)) / 2
            for k, b in enumerate(chunk):
                m = len(b["x"]); p = prob[k, :m, :m]; t = b["same"]
                v = ~torch.eye(m, dtype=torch.bool)
                right += ((p > 0.5) == t)[v].sum().item(); pairs += v.sum().item()
                g = groups(p, m)
                ok = all((g[i] == g[j]) == bool(t[i, j]) for i in range(m) for j in range(m))
                exact += ok
                if b["multi"]:
                    multi += 1; exact_multi += ok
    model.train()
    return right / pairs, exact / len(bars), exact_multi / max(1, multi)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("train"); ap.add_argument("dev"); ap.add_argument("out")
    ap.add_argument("--epochs", type=int, default=12); ap.add_argument("--layers", type=int, default=4); ap.add_argument("--dim", type=int, default=128)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--grid", type=int, default=24, help="onset classes per quarter, read by grouping_data; the data must be built at it")
    ap.add_argument("--jitter", action="store_true", help="train on positions moved by noise (JITTERS, chosen per bar)")
    args = ap.parse_args()
    torch.manual_seed(args.seed); random.seed(args.seed)
    device = torch.device("cuda")
    train, dev = torch.load(args.train), torch.load(args.dev)
    model = Grouper(args.dim, args.layers).to(device)
    opt = torch.optim.AdamW(model.parameters(), lr=3e-4, weight_decay=0.01)
    steps = args.epochs * math.ceil(len(train) / 32); sched = torch.optim.lr_scheduler.OneCycleLR(opt, 3e-4, total_steps=steps)
    print("baseline (x within 0.003 of the width):", baseline(dev))
    for epoch in range(args.epochs):
        total = 0
        for chunk, x, same, valid, pad, voice, onset, rank in batches(train, 32, True, args.jitter):
            logit, vlogit, olog, rlog = model(x.to(device), pad.to(device))
            v = valid.to(device)
            loss = (F.binary_cross_entropy_with_logits(logit[v], same.to(device)[v]) + F.binary_cross_entropy_with_logits(vlogit[v], voice.to(device)[v])
                    + 0.3 * F.cross_entropy(olog.reshape(-1, MAX_ONSET), onset.to(device).reshape(-1), ignore_index=-100)
                    + 0.3 * F.cross_entropy(rlog.reshape(-1, 3), rank.to(device).reshape(-1), ignore_index=-100))
            opt.zero_grad(); loss.backward(); opt.step(); sched.step(); total += loss.item()
        acc, ex, exm = evaluate(model, dev, device)
        print(f"epoch {epoch+1}: loss {total:.1f}  dev pairs right {100*acc:.2f}%  bars grouped exactly {100*ex:.1f}% (multi-voice {100*exm:.1f}%)", flush=True)
    torch.save(model.state_dict(), args.out)


def baseline(bars):
    exact = multi = exm = 0
    for b in bars:
        m = len(b["x"]); xs = b["x"][:, 1] / 10
        p = (abs(xs[:, None] - xs[None]) < 0.003).float()
        g = groups(p, m); ok = all((g[i] == g[j]) == bool(b["same"][i, j]) for i in range(m) for j in range(m))
        exact += ok
        if b["multi"]:
            multi += 1; exm += ok
    return f"bars grouped exactly {100*exact/len(bars):.1f}% (multi-voice {100*exm/multi:.1f}%)"


if __name__ == "__main__":
    main()
