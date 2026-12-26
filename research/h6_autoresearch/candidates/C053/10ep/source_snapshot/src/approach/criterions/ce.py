import torch
import torch.nn.functional as F

from ..h6_c053_rah import (
    accumulate_rah_stats,
    empty_rah_stats,
    radial_equalize_features,
    summarize_rah_stats,
)


class CE(torch.nn.Module):
    def __init__(self,
                 nb_classes,
                 sz_embedding,
                 device,
                 smoothing=0.0,
                 radial_equalize=False,
                 ):
        super().__init__()
        self.head = torch.nn.Linear(sz_embedding, nb_classes, device=device)
        self.smoothing = smoothing
        # C053 RAH: when True the head sees radially equalised features
        # (cosine classifier with the batch mean norm as temperature).
        # Default False keeps the parent arithmetic bit-identical.
        self.radial_equalize = bool(radial_equalize)
        self._rah_acc = empty_rah_stats() if self.radial_equalize else None

    def forward(self, features, T):
        if self.radial_equalize:
            features, stats = radial_equalize_features(features)
            with torch.no_grad():
                accumulate_rah_stats(self._rah_acc, stats)
        logits = self.head(features)
        loss = F.cross_entropy(logits, T, label_smoothing=self.smoothing)

        return loss, logits

    def rah_stats(self) -> dict:
        """Aggregated C053 RAH activation statistics for this criterion."""
        if not self.radial_equalize or self._rah_acc is None:
            return summarize_rah_stats(empty_rah_stats())
        return summarize_rah_stats(self._rah_acc)
