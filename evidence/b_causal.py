"""Stage B: counterfactual causal chain test  CONS -> ca_old -> M_D -> P_D -> D_g -> loss -> grad.

Uses the REAL classes from src/approach/lebt_controller.py (LEBTController, LEBTSpectralTransport)
against a stub appr, so the arithmetic is the deployed arithmetic, not a reimplementation.
"""
import os, sys, json, math
import torch, torch.nn as nn
from torch.utils.data import TensorDataset, DataLoader

sys.path.insert(0, "/data/hxz/official_repro/BiCyc/src")
os.environ.setdefault("GLIA_LEBT_SHADOW", "0")
os.environ["GLIA_LEBT_R1"] = "m"   # r1_arm is read from env inside __init__
from approach.lebt_controller import LEBTController, LEBTSpectralTransport

torch.manual_seed(0)
DEV = "cuda" if torch.cuda.is_available() else "cpu"
S, N_OLD, NB = 64, 20, 512

class StubAppr:
    def __init__(self):
        self.device = torch.device(DEV)
        self.nepochs = 30
        self.model = nn.Sequential(nn.Flatten(), nn.Linear(3*32*32, S), nn.ReLU()).to(DEV).eval()
        self.means = torch.randn(N_OLD, S, device=DEV)
        A = torch.randn(N_OLD, S, S, device=DEV)
        cov = A @ A.transpose(1, 2) / S + 0.1 * torch.eye(S, device=DEV)
        self.covs_raw = cov
        self.covs = cov.clone()
        self.class_ca_states = torch.zeros(100, device=DEV)

stub = StubAppr()
imgs = torch.rand(NB, 3, 32, 32)
labels = torch.zeros(NB, dtype=torch.long)
loader = DataLoader(TensorDataset(imgs, labels), batch_size=128)

def make_ctl(shared):
    return LEBTController(stub, S=S, k_act=8, n_collect=128, shared=shared, laa_arm="off")

def cons_from_domains(dom_mask, U, scale=1.0):
    m = torch.zeros(S, device=DEV); m[dom_mask] = 1.0
    return scale * (U * m) @ U.t()

results = {}
for shared in (False, True):
    ctl = make_ctl(shared)
    # first build to obtain U_old / U_new (CONS absent -> slow-Ca path)
    ctl.build(1, stub, loader)
    U = ctl.U_old.clone()
    # two CONS that differ ONLY in which 16 domains carry mass (same total trace)
    c1 = cons_from_domains(list(range(0, 16)), U, scale=1.0)
    c2 = cons_from_domains(list(range(48, 64)), U, scale=1.0)
    out = {}
    for tag, c in (("C1", c1), ("C2", c2)):
        ctl.r1_cons = c
        ctl.build(1, stub, loader)          # rebuild with r1_cons present
        out[tag] = dict(ca=ctl.ca.clone(), M_D=ctl.M_D.clone(), P_D=ctl.P_D.clone(),
                        M_A=ctl.M_A.clone(), P_A=ctl.P_A.clone())
    dca = (out["C2"]["ca"] - out["C1"]["ca"]).abs().max().item()
    dMD = (out["C2"]["M_D"] - out["C1"]["M_D"]).abs().max().item()
    dPD = (out["C2"]["P_D"] - out["C1"]["P_D"]).abs().max().item()
    dMA = (out["C2"]["M_A"] - out["C1"]["M_A"]).abs().max().item()

    # --- forward + backward through the real transport wrapper
    torch.manual_seed(7)
    mlp = nn.Sequential(nn.Linear(S, 2*S), nn.ReLU(), nn.Linear(2*S, S)).to(DEV)
    z = torch.randn(32, S, device=DEV)
    z_old = torch.randn(32, S, device=DEV)

    def loss_grad(P):
        m = nn.Sequential(nn.Linear(S, 2*S), nn.ReLU(), nn.Linear(2*S, S)).to(DEV)
        m.load_state_dict(mlp.state_dict())
        dg = LEBTSpectralTransport(m, P)
        y = dg(z)
        loss = ((y - z_old) ** 2).mean()
        g = torch.autograd.grad(loss, list(m.parameters()))
        return y.detach(), loss.item(), g

    y1, l1, g1 = loss_grad(out["C1"]["P_D"])
    y2, l2, g2 = loss_grad(out["C2"]["P_D"])
    dy = (y2 - y1).abs().max().item()
    dl = abs(l2 - l1)
    dg = max((a - b).abs().max().item() for a, b in zip(g1, g2))

    results["shared=%s" % shared] = {
        "delta_ca_old_max": dca, "delta_M_D_max": dMD, "delta_P_D_max": dPD,
        "delta_M_A_max": dMA,
        "delta_Dg_output_max": dy, "delta_loss": dl, "delta_grad_max": dg,
        "loss_C1": l1, "loss_C2": l2,
        "ca_range": [out["C1"]["ca"].min().item(), out["C1"]["ca"].max().item()],
        "M_D_mean": [out["C1"]["M_D"].mean().item(), out["C2"]["M_D"].mean().item()],
    }
    print(json.dumps({"shared": shared, **results["shared=%s" % shared]}, indent=1))

json.dump(results, open("/data/hxz/official_repro/b_causal_result.json", "w"), indent=1)
print("\nCHAIN-CLOSED(shared=False):", all(results["shared=False"][k] > 0 for k in
      ("delta_ca_old_max", "delta_M_D_max", "delta_P_D_max", "delta_Dg_output_max", "delta_grad_max")))
print("CONTROL(shared=True): delta_M_D_max =", results["shared=True"]["delta_M_D_max"])
