"""Greedy decoding with each decoder layer's keys and values kept from step to step (and the memory's cross-attention
keys and values computed once), so a step costs one token, not the whole prefix as Seq2Seq.generate's does: the same
arithmetic as the decoder layers' norm-first forward (nn.TransformerDecoderLayer), checked against generate
(test_cached_greedy.py). For reading many crops alone (eval/meter_reads.py): generate read a shard of 556 held-out
renders in 73 minutes, this in one.

Only for the plain decoder: numbered positions, no bookmark, no beat clock, no start tokens."""
from __future__ import annotations

import torch
import torch.nn.functional as F
from torch import nn

from .vocab import BOS, EOS, PAD


def supports(model) -> bool:
    return (model.position_embedding is not None and model.bookmark is None and model.beat_clock is None
            and all(type(layer) is nn.TransformerDecoderLayer and layer.norm_first for layer in model.decoder.layers))


@torch.no_grad()
def greedy_tokens(model, images: torch.Tensor, widths) -> list[list[int]]:
    """Each crop's tokens after <bos>, as generate(images, widths) gives them."""
    if not supports(model):
        raise ValueError("cached greedy decoding needs the plain decoder (numbered positions, no bookmark, no beat clock)")
    memory, padding = model.encode(images, widths)
    b, _, d = memory.shape
    layers = model.decoder.layers
    heads = layers[0].self_attn.num_heads
    split = lambda x: x.view(b, -1, heads, d // heads).transpose(1, 2)
    cross = []
    for layer in layers:
        w, bias = layer.multihead_attn.in_proj_weight, layer.multihead_attn.in_proj_bias
        cross.append((split(F.linear(memory, w[d:2 * d], bias[d:2 * d])), split(F.linear(memory, w[2 * d:], bias[2 * d:]))))
    attend = ~padding[:, None, None, :]
    steps = model.max_tokens
    keys = [torch.zeros(b, heads, steps, d // heads, device=memory.device, dtype=memory.dtype) for _ in layers]
    values = [torch.zeros_like(k) for k in keys]
    token = torch.full((b,), BOS, device=memory.device)
    done = torch.zeros(b, dtype=torch.bool, device=memory.device)
    out = []
    for t in range(steps - 1):
        x = model.token_embedding(token)[:, None] + model.position_embedding(torch.tensor([t], device=memory.device))[None]
        for layer, k_cache, v_cache, (ck, cv) in zip(layers, keys, values, cross):
            q, k, v = F.linear(layer.norm1(x), layer.self_attn.in_proj_weight, layer.self_attn.in_proj_bias).chunk(3, -1)
            k_cache[:, :, t:t + 1], v_cache[:, :, t:t + 1] = split(k), split(v)
            a = F.scaled_dot_product_attention(split(q), k_cache[:, :, :t + 1], v_cache[:, :, :t + 1])
            x = x + layer.self_attn.out_proj(a.transpose(1, 2).reshape(b, 1, d))
            w, bias = layer.multihead_attn.in_proj_weight, layer.multihead_attn.in_proj_bias
            a = F.scaled_dot_product_attention(split(F.linear(layer.norm2(x), w[:d], bias[:d])), ck, cv, attn_mask=attend)
            x = x + layer.multihead_attn.out_proj(a.transpose(1, 2).reshape(b, 1, d))
            x = x + layer.linear2(layer.activation(layer.linear1(layer.norm3(x))))
        token = model.out(model.norm(x[:, 0])).argmax(-1)
        token = torch.where(done, torch.full_like(token, PAD), token)
        out.append(token)
        done |= token == EOS
        if done.all():
            break
    return torch.stack(out, 1).tolist()
