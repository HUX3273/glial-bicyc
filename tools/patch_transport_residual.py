"""Patch bicyc_lebt.py: opt-in local residual correction of the transported means (C2).

Run from the repository root:  python tools/patch_transport_residual.py
Default (GLIA_H6_TRANSPORT_RESIDUAL unset or "off") leaves the frozen H6 path unchanged.
"""
import ast

P = "src/approach/bicyc_lebt.py"
s = open(P, encoding="utf-8").read()

# 1) after the transport-adapter training loop, estimate the per-class residual correction
a = '''        adapter.eval()
        with torch.no_grad():
            if self.adaptation_strategy == "mean":
                self.means = A_g(self.means)
'''
assert s.count(a) == 1, s.count(a)
b = '''        adapter.eval()
        # H6-PI C2: local residual correction of the transported means.  The routed
        # transport map A_g is fitted on the current task support; its systematic
        # residual there, r(x) = z_new(x) - A_g(z_old(x)), is measured once and
        # transferred to each old class c as a similarity-weighted average in the
        # OLD space (stored prototypes only; no old data, no task index).
        _res_mode = os.environ.get("GLIA_H6_TRANSPORT_RESIDUAL", "off").strip().lower()
        if _res_mode not in ("off", "kernel", "knn"):
            raise ValueError(f"GLIA_H6_TRANSPORT_RESIDUAL must be off|kernel|knn, got {_res_mode!r}")
        _res_delta = None
        if _res_mode != "off" and old_means.shape[0] > 0:
            self.model.eval()
            zs_old, zs_new = [], []
            with torch.no_grad():
                for images, _ in trn_loader:
                    images = images.to(self.device, non_blocking=True)
                    zs_old.append(self.old_model(images).float())
                    zs_new.append(self.model(images).float())
                Z_old = torch.cat(zs_old)
                Z_new = torch.cat(zs_new)
                R = Z_new - A_g(Z_old)                               # (N, S) transport residual
                D2 = torch.cdist(Z_old, old_means.float()) ** 2      # (N, C_old) old-space distances
                if _res_mode == "kernel":
                    dmin = D2.min(dim=1).values
                    sigma2 = 0.5 * dmin.median().clamp_min(1e-8)
                    W = torch.exp(-D2 / (2.0 * sigma2))
                    _res_delta = (W.t() @ R) / (W.sum(0).unsqueeze(1) + 1e-8)
                else:
                    k = min(int(os.environ.get("GLIA_H6_TRANSPORT_RESIDUAL_K", "32") or 32), Z_old.shape[0])
                    idx = D2.topk(k, dim=0, largest=False).indices    # (k, C_old)
                    _res_delta = R[idx].mean(0)                        # (C_old, S)
            print(f"[H6-PI C2] residual correction ({_res_mode}) for {old_means.shape[0]} old classes; "
                  f"mean |delta| = {float(_res_delta.norm(dim=1).mean()):.4f}", flush=True)
        with torch.no_grad():
            if self.adaptation_strategy == "mean":
                self.means = A_g(self.means)
                if _res_delta is not None:
                    self.means[: old_means.shape[0]] = self.means[: old_means.shape[0]] + _res_delta
'''
s = s.replace(a, b)

# 2) apply the correction in the pushforward loop
a = '''                    samples = dist.sample((self.N,))
                    samples_new = A_g(samples)
                    mu_new = samples_new.mean(0)
'''
assert s.count(a) == 1, s.count(a)
b = '''                    samples = dist.sample((self.N,))
                    samples_new = A_g(samples)
                    if _res_delta is not None and c < _res_delta.shape[0]:
                        samples_new = samples_new + _res_delta[c].unsqueeze(0)
                    mu_new = samples_new.mean(0)
'''
s = s.replace(a, b)

open(P, "wb").write(s.encode("utf-8"))
ast.parse(s)
print("transport residual patch applied, syntax ok")
