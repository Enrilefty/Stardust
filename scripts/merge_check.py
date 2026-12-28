"""Merged and separate lookups give the same loss and the same gradients. merge_check.py RECORDS.bin"""
import os, sys
import numpy as np, torch
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "kaggle"))
import train_gpu as T
T.NOVA = True; T.big()
rec = torch.from_numpy(np.fromfile(sys.argv[1], dtype=np.uint8, count=32 * 512).reshape(-1, 32))
torch.manual_seed(1)
net, kings, seen = T.Nova(64, list(range(32)), pairs=True), torch.arange(32), []
with torch.no_grad():
    net.ft[:-1].normal_(0, 0.02); net.pairs.normal_(0, 0.02)
own_b, opp_b, own, opp, *_ = T.decode(rec, kings, net.rows)
bag = torch.nn.functional.embedding_bag
separate = bag(own_b, net.ft, mode="sum", padding_idx=net.rows) + bag(own, net.factor, mode="sum", padding_idx=T.FEATURES)
separate.square().sum().backward(); want = net.ft.grad.clone(), net.factor.grad.clone(); net.zero_grad()
table = torch.cat([(net.ft[:-1].view(-1, T.FEATURES, net.h) + net.factor[:-1]).flatten(0, 1), net.ft[-1:]])
merged = bag(own_b, table, mode="sum", padding_idx=net.rows)
merged.square().sum().backward()
print("sums", (merged - separate).abs().max().item(), "gradients", (want[0] - net.ft.grad).abs().max().item(), (want[1] - net.factor.grad).abs().max().item(), "of", want[1].abs().max().item())
net.zero_grad(); T.loss_of(net, rec, kings, train=True).backward(); print("whole network runs; every table learns:", *(bool(p.grad.abs().sum() > 0) for p in (net.ft, net.factor, net.pairs)))
