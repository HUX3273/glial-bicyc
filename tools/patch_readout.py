"""Patch bicyc_lebt.py: opt-in alternative primary readouts (GLIA_H6_READOUT).

Run from the repository root:  python tools/patch_readout.py
The default path ("raw") is left byte-identical to frozen H6.
"""
import ast

P = "src/approach/bicyc_lebt.py"
s = open(P, encoding="utf-8").read()

# 1) constructor: read the mode once
a = '        self.class_ca_states = torch.zeros(100, device=self.device)\n'
assert s.count(a) == 1, s.count(a)
b = a + (
    '        # H6-PI D-family: opt-in primary readout.  "raw" (default) is the frozen H6\n'
    '        # raw-feature Mahalanobis path; every other mode is evaluated for ALL tasks\n'
    '        # (no task-index switch) through _h6pi_eval.\n'
    '        self._h6pi_readout = os.environ.get("GLIA_H6_READOUT", "raw").strip().lower()\n'
    '        if self._h6pi_readout not in _H6PI_READOUT_MODES:\n'
    '            raise ValueError(f"GLIA_H6_READOUT must be one of {sorted(_H6PI_READOUT_MODES)}, "\n'
    '                             f"got {self._h6pi_readout!r}")\n'
    '        self._h6pi_readout_cache = None\n'
)
s = s.replace(a, b)

# 2) module-level constant + helpers before the HarmonicBalance class
a = 'class HarmonicBalance:\n'
assert s.count(a) == 1, s.count(a)
b = '''_H6PI_READOUT_MODES = frozenset({
    "raw", "official", "raw_logdet", "rawcov", "rawcov_logdet", "raw_selfnorm",
    "truecov_qda", "official_logdet", "official_selfnorm",
})


def _h6pi_maha(x, mu, prec):
    """(N,S),(C,S),(C,S,S) -> (N,C) squared Mahalanobis distances (no autograd needed)."""
    out = torch.empty(x.shape[0], mu.shape[0], device=x.device, dtype=x.dtype)
    for c in range(mu.shape[0]):
        d = x - mu[c]
        out[:, c] = ((d @ prec[c]) * d).sum(-1)
    return out


''' + a
s = s.replace(a, b)

# 3) eval(): route to the alternative readout for every task
a = '''        if not self.lebt_active:
            return super().eval(t, val_loader)
        self._lebt.snapshot("eval_before")
'''
assert s.count(a) == 1, s.count(a)
b = '''        _mode = getattr(self, "_h6pi_readout", "raw")
        if _mode == "official":
            return super().eval(t, val_loader)
        if _mode != "raw":
            return self._h6pi_eval(t, val_loader)
        if not self.lebt_active:
            return super().eval(t, val_loader)
        self._lebt.snapshot("eval_before")
'''
s = s.replace(a, b)

# 4) the two new methods, inserted before _evaluate_raw_gate
a = '''    def _evaluate_raw_gate(self, t, val_loader):
'''
assert s.count(a) == 1, s.count(a)
b = '''    @torch.no_grad()
    def _h6pi_readout_scores(self, features):
        """Opt-in alternative primary scores (negative distance, higher is better)."""
        mode = self._h6pi_readout
        mu = self.means.detach().float()
        n = mu.shape[0]
        key = (int(self.task_offset[-1]), mode)
        cache = self._h6pi_readout_cache
        if cache is None or cache[0] != key:
            covs = self.covs.detach().float()
            S = covs.shape[-1]
            eye = torch.eye(S, device=covs.device, dtype=covs.dtype)
            P_o = self.covs_inverted.detach().float()
            shrunk = torch.stack([0.5 * (c + c.t()) + 3.0 * torch.diagonal(c).mean() * eye + 1e-8 * eye
                                  for c in covs])
            P_r = torch.linalg.inv(shrunk)
            d_mean = torch.diagonal(covs, dim1=1, dim2=2).mean(-1).clamp_min(1e-8)
            reg = 0.5 * (covs + covs.transpose(1, 2)) + (1e-6 * d_mean).view(-1, 1, 1) * eye
            P_t = torch.linalg.inv(reg)
            cache = (key, {
                "P_o": P_o, "P_r": P_r, "P_t": P_t,
                "logdet_o": -torch.logdet(P_o), "logdet_r": -torch.logdet(P_r),
                "logdet_t": torch.logdet(reg),
                "tr_o": torch.stack([(P_o[c] * covs[c]).sum() for c in range(n)]).clamp_min(1e-12),
            })
            self._h6pi_readout_cache = cache
        c = cache[1]
        x = features.detach().float()
        if mode in ("official", "official_logdet", "official_selfnorm"):
            d = _h6pi_maha(F.normalize(x, p=2, dim=-1), F.normalize(mu, p=2, dim=-1), c["P_o"])
        elif mode in ("rawcov", "rawcov_logdet"):
            d = _h6pi_maha(x, mu, c["P_r"])
        elif mode == "truecov_qda":
            d = _h6pi_maha(x, mu, c["P_t"])
        else:
            d = _h6pi_maha(x, mu, c["P_o"])
        if mode in ("raw_logdet", "official_logdet"):
            d = d + c["logdet_o"].unsqueeze(0)
        elif mode == "rawcov_logdet":
            d = d + c["logdet_r"].unsqueeze(0)
        elif mode == "truecov_qda":
            d = d + c["logdet_t"].unsqueeze(0)
        if mode in ("raw_selfnorm", "official_selfnorm"):
            d = d / c["tr_o"].unsqueeze(0)
        return -d

    @torch.no_grad()
    def _h6pi_eval(self, t, val_loader):
        """Task-agnostic / task-aware accuracy under the opt-in primary readout."""
        from torchmetrics import Accuracy as _AccND
        self.model.eval()
        n = self.means.shape[0]
        tag_acc = _AccND("multiclass", num_classes=n)
        taw_acc = _AccND("multiclass", num_classes=self.classes_in_tasks[t])
        offset = self.task_offset[t]
        for images, target in val_loader:
            images = images.to(self.device, non_blocking=True)
            features = self.model(images)
            logits = self._h6pi_readout_scores(features)
            tag_preds = torch.argmax(logits, dim=1)
            taw_preds = torch.argmax(logits[:, offset:offset + self.classes_in_tasks[t]], dim=1) + offset
            tag_acc.update(tag_preds.cpu(), target)
            taw_acc.update(taw_preds.cpu(), target)
        return 0, float(taw_acc.compute()), float(tag_acc.compute())

''' + a
s = s.replace(a, b)

open(P, "wb").write(s.encode("utf-8"))
ast.parse(s)
print("readout patch applied, syntax ok")
