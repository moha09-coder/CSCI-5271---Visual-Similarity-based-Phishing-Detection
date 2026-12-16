"""Compare individual component predictions; no fitting or training."""
from pathlib import Path
import numpy as np
import pandas as pd
from sklearn.metrics.pairwise import cosine_similarity

names = ['RGB', 'Grayscale', 'HOG', 'HSV']
root = Path('brand_evaluation_all')
out = Path('component_overlap_all')
out.mkdir(exist_ok=True)
refs = pd.read_csv(root / 'reference_manifest.csv')
queries = pd.read_csv(root / 'test_manifest.csv')
candidates = refs.brand.to_numpy(dtype=str)
labels = queries.brand.to_numpy(dtype=str)
paths = queries.logo_path.to_numpy(dtype=str)
if refs.brand.duplicated().any():
    raise ValueError('Expected one reference per brand.')
lookup = {b: i for i, b in enumerate(candidates)}
targets = np.array([lookup[b] for b in labels])

def load_cache(path):
    if not path.exists():
        return None
    with np.load(path, allow_pickle=False) as d:
        if not (np.array_equal(d['candidates'], candidates)
                and np.array_equal(d['query_brands'], labels)
                and np.array_equal(d['query_paths'], paths)):
            return None
        s = d['scores']
        if s.shape != (len(queries), len(refs), 4) or not np.isfinite(s).all():
            return None
        return s

scores = None
for cache in [out / 'candidate_scores.npz', Path('fusion_evaluation_all/candidate_scores.npz')]:
    scores = load_cache(cache)
    if scores is not None:
        print('Using cached scores:', cache, flush=True)
        break
if scores is None:
    from eval_involution_components import (
        APWGFeature, RGB_TRANSFORM, GRAY_TRANSFORM, build_feature_extractor,
        extract_involution_features, handcrafted_features, hog_feature, hsv_feature,
    )
    model = build_feature_extractor('finetune277_models/final.pdparams')
    views = []
    for name, transform in [('RGB', RGB_TRANSFORM), ('Grayscale', GRAY_TRANSFORM)]:
        print('Evaluating', name, flush=True)
        rf = extract_involution_features(APWGFeature(refs.copy(), transform), model)
        qf = extract_involution_features(APWGFeature(queries.copy(), transform), model)
        views.append(cosine_similarity(qf, rf).astype(np.float32))
        del rf, qf
    for name, fn in [('HOG', hog_feature), ('HSV', hsv_feature)]:
        print('Evaluating', name, flush=True)
        rf = handcrafted_features(refs.logo_path.tolist(), fn)
        qf = handcrafted_features(queries.logo_path.tolist(), fn)
        views.append(cosine_similarity(qf, rf).astype(np.float32))
        del rf, qf
    scores = np.stack(views, axis=-1)
    if not np.isfinite(scores).all():
        raise ValueError('Nonfinite similarity scores')
    np.savez_compressed(out / 'candidate_scores.npz', scores=scores,
                        candidates=candidates, query_brands=labels, query_paths=paths, targets=targets)

preds = queries.copy()
correct = pd.DataFrame(index=queries.index)
for i, name in enumerate(names):
    winners = scores[:, :, i].argmax(axis=1)
    preds[name + '_prediction'] = candidates[winners]
    preds[name + '_correct'] = correct[name] = candidates[winners] == labels
    preds[name + '_true_similarity'] = scores[np.arange(len(labels)), targets, i]
    preds[name + '_best_similarity'] = scores[np.arange(len(labels)), winners, i]
preds.to_csv(out / 'query_predictions.csv', index=False)

n = len(labels)
rows = []
for name in names:
    others = [c for c in names if c != name]
    row = {'component': name, 'correct': int(correct[name].sum()),
           'accuracy_pct': 100 * correct[name].mean(),
           'exclusive_correct': int((correct[name] & ~correct[others].any(axis=1)).sum())}
    for other in others:
        row['also_correct_' + other] = int((correct[name] & correct[other]).sum())
        row['correct_when_' + other + '_failed'] = int((correct[name] & ~correct[other]).sum())
    rows.append(row)
summary = pd.DataFrame(rows)
summary.to_csv(out / 'overlap_summary.csv', index=False)
print('\n=== INDIVIDUAL CONTRIBUTION ===')
print(summary[['component', 'correct', 'accuracy_pct', 'exclusive_correct']].to_string(index=False))
print('\n=== PAIRWISE CORRECT PREDICTIONS ===')
print(correct.astype(int).T.dot(correct.astype(int)).to_string())
print('\nRGB correct when grayscale failed:', int((correct.RGB & ~correct.Grayscale).sum()))
print('Grayscale correct when RGB failed:', int((correct.Grayscale & ~correct.RGB).sum()))
both_failed = ~correct.RGB & ~correct.Grayscale
for name in ['HOG', 'HSV']:
    subset = correct[name]
    print('\n===', name, 'CORRECT CASES ===')
    for title, mask in [('Both RGB and grayscale correct', correct.RGB & correct.Grayscale),
                        ('Only RGB correct', correct.RGB & ~correct.Grayscale),
                        ('Only grayscale correct', ~correct.RGB & correct.Grayscale),
                        ('Neither RGB nor grayscale correct', both_failed)]:
        print(title + ':', int((subset & mask).sum()))
    preds.loc[subset & both_failed].to_csv(out / (name.lower() + '_rescues.csv'), index=False)
print('\nRGB or grayscale correct:', int(correct[['RGB','Grayscale']].any(axis=1).sum()))
print('HOG or HSV correct when both failed:', int((both_failed & correct[['HOG','HSV']].any(axis=1)).sum()))
print('At least one component correct:', int(correct.any(axis=1).sum()), '/', n)
print('All four failed:', int((~correct.any(axis=1)).sum()))
patterns = correct.groupby(names).size().rename('count').reset_index()
patterns.to_csv(out / 'correctness_patterns.csv', index=False)
print('\nSaved results to', out.resolve())
