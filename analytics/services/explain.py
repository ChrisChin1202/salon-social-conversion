"""模型可解釋性：Permutation Importance（以原始欄位為單位）。"""
from sklearn.inspection import permutation_importance

from .features import FEATURE_LABELS


def permutation_importance_top(pipe, X, y, task, k=15, seed=42) -> list[dict]:
    scoring = 'roc_auc' if task == 'clf' else 'neg_mean_absolute_error'
    r = permutation_importance(pipe, X, y, scoring=scoring, n_repeats=5,
                               random_state=seed, n_jobs=1)
    items = [{'feature': c, 'label': FEATURE_LABELS.get(c, c),
              'importance': round(float(m), 5), 'std': round(float(s), 5)}
             for c, m, s in zip(X.columns, r.importances_mean, r.importances_std)]
    items.sort(key=lambda d: d['importance'], reverse=True)
    return items[:k]
