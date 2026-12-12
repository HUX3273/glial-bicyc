"""Patch bicyc_lebt.py: opt-in reliability-tempered class gate (GLIA_H6_CA_GATE) + unified raw readout.

Run from the repository root:  python tools/patch_ca_gate.py
Default behaviour (gate disabled) is unchanged.
"""
import ast

P = "src/approach/bicyc_lebt.py"
s = open(P, encoding="utf-8").read()

# 1) constructor: gate strength + accumulator
a = '        self._h6pi_readout_cache = None\n'
assert s.count(a) == 1, s.count(a)
b = a + (
    '        # H6-PI D-gate: reliability-tempered class gate.  S_c is the accumulated squared\n'
    '        # displacement of class c\'s prototype across all transports it has undergone\n'
    '        # (a stored learning-process statistic; no task index, no old data).\n'
    '        self._h6pi_ca_gate = float(os.environ.get("GLIA_H6_CA_GATE", "0") or 0)\n'
    '        self._h6pi_acc_sq_disp = torch.zeros(0, device=self.device)\n'
)
s = s.replace(a, b)

# 2) mode list
a = '    "truecov_qda", "official_logdet", "official_selfnorm",\n'
assert s.count(a) == 1, s.count(a)
s = s.replace(a, '    "truecov_qda", "official_logdet", "official_selfnorm", "raw_gate", "off_gate",\n')

# 3) accumulate displacement after each transport (hook adapt_distributions)
a = '''        if old_mu is not None and old_mu.shape[0] > 0:
            self._bh.observe_drift(old_mu, old_cov,
'''
assert s.count(a) == 1, s.count(a)
b = '''        if old_mu is not None and old_mu.shape[0] > 0:
            with torch.no_grad():
                _d2 = ((self.means[:old_n].detach().float() - old_mu.float()) ** 2).sum(1)
                if self._h6pi_acc_sq_disp.numel() < old_n:
                    self._h6pi_acc_sq_disp = torch.zeros(old_n, device=self.device)
                self._h6pi_acc_sq_disp[:old_n] += _d2.to(self.device)
        if old_mu is not None and old_mu.shape[0] > 0:
            self._bh.observe_drift(old_mu, old_cov,
'''
s = s.replace(a, b)

# 4) pad the accumulator for new classes in create_distributions
a = '''        out = super().create_distributions(t, trn_loader, val_loader, num_classes_in_t)
'''
assert s.count(a) == 1, s.count(a)
b = '''        out = super().create_distributions(t, trn_loader, val_loader, num_classes_in_t)
        with torch.no_grad():
            _n = int(self.means.shape[0])
            if self._h6pi_acc_sq_disp.numel() < _n:
                self._h6pi_acc_sq_disp = torch.cat(
                    [self._h6pi_acc_sq_disp, torch.zeros(_n - self._h6pi_acc_sq_disp.numel(), device=self.device)])
'''
s = s.replace(a, b)

# 5) scores: gate modes
a = '''        if mode in ("raw_selfnorm", "official_selfnorm"):
            d = d / c["tr_o"].unsqueeze(0)
        return -d
'''
assert s.count(a) == 1, s.count(a)
b = '''        if mode in ("raw_selfnorm", "official_selfnorm"):
            d = d / c["tr_o"].unsqueeze(0)
        if mode in ("raw_gate", "off_gate"):
            gate = (1.0 - float(self._h6pi_ca_gate) * c["sq_over_trace"]).clamp(min=0.5, max=1.0)
            d = d * gate.unsqueeze(0)
        return -d
'''
s = s.replace(a, b)

# 6) cache: store sq_over_trace
a = '''                "tr_o": torch.stack([(P_o[c] * covs[c]).sum() for c in range(n)]).clamp_min(1e-12),
            })
'''
assert s.count(a) == 1, s.count(a)
b = '''                "tr_o": torch.stack([(P_o[c] * covs[c]).sum() for c in range(n)]).clamp_min(1e-12),
                "sq_over_trace": self._h6pi_acc_sq_disp[:n].detach().float()
                                 / torch.diagonal(covs, dim1=1, dim2=2).sum(-1).clamp_min(1e-12),
            })
'''
s = s.replace(a, b)



# 7) the normalized branch must include off_gate
a = '        if mode in ("official", "official_logdet", "official_selfnorm"):\n'
assert s.count(a) == 1, s.count(a)
s = s.replace(a, '        if mode in ("official", "official_logdet", "official_selfnorm", "off_gate"):\n')
open(P, "wb").write(s.encode("utf-8"))
ast.parse(s)
print("ca-gate patch applied, syntax ok")
