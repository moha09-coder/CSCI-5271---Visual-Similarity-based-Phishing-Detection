"""Learn nonnegative logo-matching fusion weights using existing manifests.
Run beside eval_involution_components.py in env_involution.
No modifications to Involution weights, images, or the previous evaluation.
"""
import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.optimize import minimize
from scipy.special import logsumexp
from sklearn.metrics.pairwise import cosine_similarity

COMPONENTS = ['RGB', 'Grayscale', 'HOG', 'HSV']


def score_all_pairs(refs, queries, weights):
    # Import only during feature extraction, so cached scores can be trained independently.
    from eval_involution_components import (
        APWGFeature, RGB_TRANSFORM, GRAY_TRANSFORM, build_feature_extractor,
        extract_involution_features, handcrafted_features, hog_feature, hsv_feature,
    )
    model = build_feature_extractor(str(weights))
    scores = []
    for name, transform in [('RGB', RGB_TRANSFORM), ('Grayscale', GRAY_TRANSFORM)]:
        print('Extracting', name, 'features...', flush=True)
        rf = extract_involution_features(APWGFeature(refs.copy(), transform), model)
        qf = extract_involution_features(APWGFeature(queries.copy(), transform), model)
        scores.append(cosine_similarity(qf, rf).astype(np.float32))
        del rf, qf
    for name, fn in [('HOG', hog_feature), ('HSV', hsv_feature)]:
        print('Extracting', name, 'features...', flush=True)
        rf = handcrafted_features(refs.logo_path.tolist(), fn)
        qf = handcrafted_features(queries.logo_path.tolist(), fn)
        scores.append(cosine_similarity(qf, rf).astype(np.float32))
        del rf, qf
    return np.stack(scores, axis=-1)


def brand_balanced_weights(labels):
    _, inverse, counts = np.unique(labels, return_inverse=True, return_counts=True)
    weights = 1.0 / counts[inverse]
    return weights / weights.sum()


def fit_coefficients(scores, targets, labels, reg):
    # Conditional multinomial logistic regression: P(correct brand | query).
    # The four coefficients are constrained to be nonnegative.
    x = np.ascontiguousarray(scores, dtype=np.float64)
    n, c, d = x.shape
    flat = x.reshape(n*c, d)
    row = np.arange(n)
    importance = brand_balanced_weights(labels)
    true_x = x[row, targets]

    def objective(beta):
        logits = (flat @ beta).reshape(n, c)
        norm = logsumexp(logits, axis=1)
        loss = np.dot(importance, norm - logits[row, targets])
        p = np.exp(logits - norm[:, None])
        p[row, targets] -= 1.0
        grad = flat.T @ (p * importance[:, None]).reshape(-1)
        return float(loss + 0.5*reg*np.dot(beta, beta)), grad + reg*beta

    result = minimize(objective, np.ones(d), jac=True, method='L-BFGS-B',
                      bounds=[(0.0, None)]*d, options={'maxiter': 300, 'ftol': 1e-10})
    if not result.success or not np.all(np.isfinite(result.x)):
        raise RuntimeError('Optimization failed: ' + str(result.message))
    if result.x.sum() <= 1e-10:
        raise RuntimeError('The fitted coefficients are all zero; no usable normalized weights.')
    return result.x


def evaluate(scores, targets, labels, beta):
    logits = np.einsum('ncd,d->nc', scores, beta)
    winners = logits.argmax(axis=1)
    correct = winners == targets
    importance = brand_balanced_weights(labels)
    return {'queries': int(len(targets)), 'brands': int(len(np.unique(labels))),
            'top1_accuracy_pct': float(100*correct.mean()),
            'macro_top1_accuracy_pct': float(100*np.dot(importance, correct)),
            'mean_true_brand_similarity': float(logits[np.arange(len(targets)), targets].mean()),
            'predictions': winners}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--input', default='brand_evaluation_all')
    parser.add_argument('--output', default='fusion_evaluation_all')
    parser.add_argument('--weights', default='finetune277_models/final.pdparams')
    parser.add_argument('--seed', type=int, default=42)
    args = parser.parse_args()
    root = Path(args.input).resolve()
    out = Path(args.output).resolve()
    out.mkdir(parents=True, exist_ok=True)
    refs = pd.read_csv(root / 'reference_manifest.csv')
    queries = pd.read_csv(root / 'test_manifest.csv')
    for df in (refs, queries):
        if not {'brand', 'logo_path'}.issubset(df.columns) or df.empty or df[['brand','logo_path']].isna().any().any():
            raise ValueError('Invalid input manifest.')
    if refs.brand.duplicated().any():
        raise ValueError('This training script requires exactly one reference per brand.')
    if set(refs.logo_path) & set(queries.logo_path):
        raise ValueError('Reference/query paths overlap.')
    candidates = refs.brand.to_numpy(dtype=str)
    labels = queries.brand.to_numpy(dtype=str)
    brand_to_index = {brand: i for i, brand in enumerate(candidates)}
    targets = np.array([brand_to_index[b] for b in labels], dtype=np.int64)

    # Split by query brand, not random individual logo. All references remain candidates.
    brands = np.unique(labels)
    if len(brands) < 5:
        raise ValueError('At least five query brands are required.')
    brands = np.random.RandomState(args.seed).permutation(brands)
    a, b = int(.6*len(brands)), int(.8*len(brands))
    groups = {'train': brands[:a], 'validation': brands[a:b], 'test': brands[b:]}
    indices = {key: np.flatnonzero(np.isin(labels, value)) for key, value in groups.items()}
    for key, idx in indices.items():
        print(key, ':', len(idx), 'queries /', len(groups[key]), 'brands', flush=True)
    pd.DataFrame([(brand, split) for split, names in groups.items() for brand in names],
                 columns=['brand', 'split']).to_csv(out / 'brand_split.csv', index=False)

    # Existing CSVs contain aggregates only; regenerate aligned candidate scores.
    # Reuse previously computed similarity scores.
    cache_path = out / 'candidate_scores.npz'

    if not cache_path.exists():
        raise FileNotFoundError(
            f"Similarity cache not found: {cache_path}"
        )

    print('Loading cached similarity scores...', flush=True)

    with np.load(cache_path, allow_pickle=False) as cache:

        checks = {
            'candidates': candidates,
            'query_brands': labels,
            'query_paths': queries.logo_path.to_numpy(dtype=str),
            'targets': targets
        }

        for key, expected in checks.items():
            if not np.array_equal(cache[key], expected):
                raise ValueError(
                    f"Cache alignment mismatch: {key}"
                )

        scores = cache['scores']

    print('Cache alignment verified.', flush=True)
    print('Loaded score matrix:', scores.shape, flush=True)

    if scores.shape != (len(queries), len(refs), 4) or not np.isfinite(scores).all():
        raise ValueError('Unexpected score matrix shape or non-finite values.')
    np.savez_compressed(out / 'candidate_scores.npz', scores=scores,
                        targets=targets, candidates=candidates, query_brands=labels,
                        query_paths=queries.logo_path.to_numpy(dtype=str))
    tr, va, te = (indices[s] for s in ('train', 'validation', 'test'))
    # Select regularization on validation macro accuracy; prefer stronger regularization on ties.
    trials = []
    for reg in (0.01, 0.001, 0.0001):
        beta = fit_coefficients(scores[tr], targets[tr], labels[tr], reg)
        weights = beta / beta.sum()
        ev = evaluate(scores[va], targets[va], labels[va], weights)
        trials.append((ev['macro_top1_accuracy_pct'], reg, beta))
        print('Validation: reg=', reg, 'macro accuracy=', ev['macro_top1_accuracy_pct'],
              'weights=', weights, flush=True)
    _, reg, beta = max(trials, key=lambda t: (t[0], t[1]))
    # Keep the selected trained model frozen; test set is used only for evaluation.
    weights = beta / beta.sum()
    configurations = {name: np.eye(4)[i] for i, name in enumerate(COMPONENTS)}
    configurations['Equal fusion'] = np.ones(4)/4
    configurations['Learned fusion'] = weights
    results = []
    predictions = queries.copy()
    predictions['split'] = ''
    for split, idx in indices.items():
        predictions.loc[idx, 'split'] = split
        for name, w in configurations.items():
            ev = evaluate(scores[idx], targets[idx], labels[idx], w)
            winners = ev.pop('predictions')
            predictions.loc[idx, name + '_prediction'] = candidates[winners]
            results.append({'split': split, 'configuration': name, **ev})
    summary = pd.DataFrame(results)
    summary.to_csv(out / 'fusion_summary.csv', index=False, float_format='%.6f')
    predictions.to_csv(out / 'query_predictions.csv', index=False)
    metadata = {'method': 'Nonnegative conditional multinomial logistic regression, L2 regularized, brand-balanced loss',
                'seed': args.seed, 'selected_regularization': reg,
                'coefficients': dict(zip(COMPONENTS, beta.tolist())),
                'normalized_weights': dict(zip(COMPONENTS, weights.tolist())),
                'validation_trials': [{'regularization': r, 'macro_top1_accuracy_pct': acc,
                                       'weights': dict(zip(COMPONENTS, (v/v.sum()).tolist()))}
                                      for acc, r, v in trials],
                'split_brand_counts': {s: len(v) for s,v in groups.items()},
                'split_query_counts': {s: len(v) for s,v in indices.items()},
                'candidate_brands': len(candidates),
                'limitations': 'Closed-set existing logo matching; not website phishing detection or false positive estimation. No controlled recoloring evaluation. Pretrained model training overlap and near-duplicates not excluded. Original 0.7 cutoff is not transferred to fusion.'}
    (out / 'learned_weights.json').write_text(json.dumps(metadata, indent=2)+'\n', encoding='utf-8')
    print('\nLearned weights:', json.dumps(metadata['normalized_weights'], indent=2))
    print('\nHeld-out test results:\n', summary[summary.split=='test'].to_string(index=False))
    print('\nSaved to', out)


if __name__ == '__main__':
    main()
