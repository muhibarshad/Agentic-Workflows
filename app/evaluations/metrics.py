"""Evaluation metrics: accuracy, per-label precision/recall/F1, set recall."""

from __future__ import annotations

from collections import Counter


def accuracy(pairs: list[tuple]) -> float:
    return round(sum(1 for p, e in pairs if p == e) / len(pairs), 4) if pairs else 0.0


def per_label(pairs: list[tuple]) -> dict[str, dict]:
    labels = sorted({e for _, e in pairs} | {p for p, _ in pairs})
    tp, fp, fn = Counter(), Counter(), Counter()
    for p, e in pairs:
        if p == e:
            tp[e] += 1
        else:
            fp[p] += 1
            fn[e] += 1
    out = {}
    for label in labels:
        prec = tp[label] / (tp[label] + fp[label]) if tp[label] + fp[label] else 0.0
        rec = tp[label] / (tp[label] + fn[label]) if tp[label] + fn[label] else 0.0
        f1 = 2 * prec * rec / (prec + rec) if prec + rec else 0.0
        out[label] = {
            "precision": round(prec, 4),
            "recall": round(rec, 4),
            "f1": round(f1, 4),
            "support": tp[label] + fn[label],
        }
    return out


def set_recall(predicted: set, expected: set) -> float:
    return 1.0 if not expected else round(len(predicted & expected) / len(expected), 4)


def binary_metrics(pairs: list[tuple[bool, bool]]) -> dict:
    tp = sum(1 for p, e in pairs if p and e)
    tn = sum(1 for p, e in pairs if not p and not e)
    fp = sum(1 for p, e in pairs if p and not e)
    fn = sum(1 for p, e in pairs if not p and e)
    prec = tp / (tp + fp) if tp + fp else 0.0
    rec = tp / (tp + fn) if tp + fn else 0.0
    return {
        "accuracy": round((tp + tn) / len(pairs), 4) if pairs else 0.0,
        "precision": round(prec, 4),
        "recall": round(rec, 4),
        "false_positive_rate": round(fp / (fp + tn), 4) if fp + tn else 0.0,
        "tp": tp,
        "tn": tn,
        "fp": fp,
        "fn": fn,
    }
