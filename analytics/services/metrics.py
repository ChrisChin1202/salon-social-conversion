"""評估指標與圖表資料。"""
import numpy as np
import pandas as pd
from sklearn.calibration import calibration_curve
from sklearn.metrics import (accuracy_score, confusion_matrix, f1_score,
                             mean_absolute_error, mean_poisson_deviance,
                             mean_squared_error, precision_score, r2_score,
                             recall_score, roc_auc_score, roc_curve)


def clf_metrics(y, proba, thr=0.5) -> dict:
    pred = (np.asarray(proba) >= thr).astype(int)
    auc = roc_auc_score(y, proba) if len(set(y)) > 1 else 0.5
    return {
        'accuracy': accuracy_score(y, pred),
        'precision': precision_score(y, pred, zero_division=0),
        'recall': recall_score(y, pred, zero_division=0),
        'f1': f1_score(y, pred, zero_division=0),
        'auc': auc,
    }


def confusion(y, proba, thr=0.5) -> list[list[int]]:
    pred = (np.asarray(proba) >= thr).astype(int)
    return confusion_matrix(y, pred, labels=[0, 1]).tolist()


def roc_points(y, proba, max_points=60) -> list[list[float]]:
    fpr, tpr, _ = roc_curve(y, proba)
    idx = np.linspace(0, len(fpr) - 1, min(max_points, len(fpr))).astype(int)
    return [[round(float(fpr[i]), 4), round(float(tpr[i]), 4)] for i in idx]


def calibration_points(y, proba, bins=10) -> list[list[float]]:
    frac, mean = calibration_curve(y, proba, n_bins=bins, strategy='quantile')
    return [[round(float(m), 4), round(float(f), 4)] for m, f in zip(mean, frac)]


def reg_metrics(y, pred) -> dict:
    pred = np.clip(np.asarray(pred, dtype=float), 1e-6, None)
    return {
        'mae': mean_absolute_error(y, pred),
        'rmse': float(np.sqrt(mean_squared_error(y, pred))),
        'r2': r2_score(y, pred),
        'poisson_dev': mean_poisson_deviance(y, pred),
    }


def scatter_points(y, pred, max_points=400, seed=42) -> list[list[float]]:
    y = np.asarray(y)
    pred = np.asarray(pred)
    idx = np.arange(len(y))
    if len(idx) > max_points:
        idx = np.random.default_rng(seed).choice(idx, max_points, replace=False)
    return [[int(y[i]), round(float(pred[i]), 3)] for i in idx]


def lift_by_decile(y, pred) -> list[dict]:
    """依預測值分 10 組（1 = 預測最高），比較實際平均。"""
    d = pd.DataFrame({'y': np.asarray(y), 'p': np.asarray(pred)})
    d['decile'] = pd.qcut(d['p'].rank(method='first', ascending=False), 10, labels=range(1, 11))
    g = d.groupby('decile', observed=True).agg(actual=('y', 'mean'), predicted=('p', 'mean'))
    return [{'decile': int(k), 'actual': round(float(r.actual), 4),
             'predicted': round(float(r.predicted), 4)} for k, r in g.iterrows()]
