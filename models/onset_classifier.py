"""Shared neural classifier and evaluation helpers for the canonical onset study."""

from __future__ import annotations

import numpy as np
import pytorch_lightning as pl
import torch
from sklearn.metrics import (average_precision_score, brier_score_loss,
                             precision_recall_curve, precision_score,
                             recall_score, roc_auc_score)
from torch import nn


class OccurrenceModule(pl.LightningModule):
    def __init__(self, input_size: int) -> None:
        super().__init__()
        self.save_hyperparameters()
        self.network = nn.Sequential(
            nn.Linear(input_size, 64), nn.GELU(), nn.Dropout(0.2),
            nn.Linear(64, 32), nn.GELU(), nn.Dropout(0.1), nn.Linear(32, 1),
        )

    def forward(self, features: torch.Tensor) -> torch.Tensor:
        return self.network(features).squeeze(-1)

    def training_step(self, batch, batch_index):
        features, labels = batch
        loss = nn.functional.binary_cross_entropy_with_logits(self(features), labels)
        self.log("train_loss", loss, on_epoch=True, batch_size=len(labels))
        return loss

    def validation_step(self, batch, batch_index):
        features, labels = batch
        loss = nn.functional.binary_cross_entropy_with_logits(self(features), labels)
        self.log("val_loss", loss, on_epoch=True, prog_bar=True, batch_size=len(labels))

    def configure_optimizers(self):
        return torch.optim.AdamW(self.parameters(), lr=0.001, weight_decay=0.001)


def select_threshold(labels: np.ndarray, scores: np.ndarray) -> float:
    precision, recall, thresholds = precision_recall_curve(labels, scores)
    f1 = 2 * precision[:-1] * recall[:-1] / np.maximum(precision[:-1] + recall[:-1], 1e-12)
    return float(thresholds[int(np.argmax(f1))])


def metrics(labels: np.ndarray, scores: np.ndarray, threshold: float) -> dict:
    predicted = scores >= threshold
    negative = labels == 0
    precision, recall, thresholds = precision_recall_curve(labels, scores)
    calibration = []
    for lower, upper in zip(np.linspace(0, 1, 11)[:-1], np.linspace(0, 1, 11)[1:]):
        mask = (scores >= lower) & ((scores < upper) if upper < 1 else (scores <= upper))
        if mask.any():
            calibration.append({"count": int(mask.sum()), "mean_score": float(scores[mask].mean()), "observed_fraction": float(labels[mask].mean())})
    return {"rows": len(labels), "positives": int(labels.sum()),
            "average_precision": float(average_precision_score(labels, scores)),
            "roc_auc": float(roc_auc_score(labels, scores)),
            "precision": float(precision_score(labels, predicted, zero_division=0)),
            "recall": float(recall_score(labels, predicted)),
            "brier_score": float(brier_score_loss(labels, scores)),
            "false_positive_rate": float(predicted[negative].mean()), "threshold": threshold,
            "calibration_bins": calibration,
            "pr_curve": {"precision": precision.tolist(), "recall": recall.tolist(), "thresholds": thresholds.tolist()}}