"""Evaluate existing held-out logo variants from expand277 (no image generation).
Run beside eval_involution_components.py in the Involution environment.
"""
import argparse
import hashlib
import json
import os
from collections import defaultdict
from pathlib import Path

import cv2
import numpy as np
import pandas as pd
from sklearn.metrics.pairwise import cosine_similarity

SELECTED_20 = [
    'Chase Personal Banking', 'Bank of America', 'HSBC Bank',
    'American Express', 'Wells Fargo & Company', 'Facebook', 'Instagram',
    'LinkedIn Corporation', 'WhatsApp', 'Twitter, Inc', 'Google', 'Apple',
    'Adobe', 'Dropbox', 'zoominfo', 'Amazon', 'PayPal', 'eBay', 'Vodafone', 'AT&T',
]


def image_digest(path):
    # Hash decoded pixels, not file bytes, to exclude exact duplicate images.
    image = cv2.imread(str(path), cv2.IMREAD_COLOR)
    if image is None:
        return None
    h = hashlib.sha256()
    h.update(str(image.shape).encode('ascii'))
    h.update(image.tobytes())
    return h.hexdigest()


def create_split(csv_path, root, cohort, reference_count, max_tests, seed):
    data = pd.read_csv(csv_path)
    if not {'filename', 'brand'}.issubset(data.columns):
        raise ValueError('Reference CSV must have filename and brand columns.')
    if cohort == 'selected20':
        missing = sorted(set(SELECTED_20) - set(data['brand'].astype(str)))
        if missing:
            print('Selected brands absent from CSV:', missing)
        data = data[data['brand'].isin(SELECTED_20)]
    groups = defaultdict(list)
    owners = defaultdict(set)
    unreadable = 0
    for filename, brand in data[['filename', 'brand']].dropna().itertuples(index=False, name=None):
        path = (root / str(filename)).resolve()
        digest = image_digest(path) if path.is_file() else None
        if digest is None:
            unreadable += 1
            continue
        groups[str(brand)].append((str(path), digest))
        owners[digest].add(str(brand))
    rng = np.random.RandomState(seed)
    refs, tests, coverage = [], [], []
    for brand in sorted(groups):
        unique = {}
        for path, digest in sorted(groups[brand]):
            # Exclude identical pixels attributed to more than one brand.
            if len(owners[digest]) == 1:
                unique.setdefault(digest, path)
        paths = sorted(unique.values())
        if not paths:
            coverage.append({'brand': brand, 'unique_images': 0, 'references': 0, 'tests': 0})
            continue
        order = rng.permutation(len(paths))
        paths = [paths[i] for i in order]
        # Preserve a held-out query when a brand has two or more distinct images.
        n_ref = min(reference_count, max(1, len(paths) - 1))
        queries = paths[n_ref:]
        if max_tests > 0:
            queries = queries[:max_tests]
        refs.extend({'brand': brand, 'logo_path': p} for p in paths[:n_ref])
        tests.extend({'brand': brand, 'logo_path': p} for p in queries)
        coverage.append({'brand': brand, 'unique_images': len(paths),
                         'references': n_ref, 'tests': len(queries)})
    return pd.DataFrame(refs), pd.DataFrame(tests), pd.DataFrame(coverage), unreadable


def evaluate_view(query_features, ref_features, query_brands, ref_brands, batch=128):
    """Return closed-set top-1 correctness and same-brand similarity per query."""
    by_brand = {brand: np.flatnonzero(ref_brands == brand) for brand in np.unique(ref_brands)}
    true_scores, best_scores, correct = [], [], []
    for start in range(0, len(query_brands), batch):
        sim = cosine_similarity(query_features[start:start+batch], ref_features)
        for row, brand in zip(sim, query_brands[start:start+batch]):
            true_scores.append(float(np.max(row[by_brand[brand]])))
            winner = int(np.argmax(row))
            best_scores.append(float(row[winner]))
            correct.append(bool(ref_brands[winner] == brand))
    return np.asarray(true_scores), np.asarray(best_scores), np.asarray(correct)


def summarize_view(name, true_scores, best_scores, correct, labels):
    per_brand = pd.DataFrame({'brand': labels, 'score': true_scores, 'correct': correct}).groupby('brand')
    row = {
        'component': name,
        'queries': int(len(labels)),
        'tested_brands': int(len(np.unique(labels))),
        'mean_true_brand_similarity': float(np.mean(true_scores)),
        'std_true_brand_similarity': float(np.std(true_scores, ddof=1)) if len(labels)>1 else 0.0,
        'median_true_brand_similarity': float(np.median(true_scores)),
        'macro_mean_true_brand_similarity': float(per_brand['score'].mean().mean()),
        'top1_accuracy_pct': float(np.mean(correct)*100),
        'macro_top1_accuracy_pct': float(per_brand['correct'].mean().mean()*100),
    }
    if name == 'RGB Involution':
        accepted = best_scores >= 0.7
        row.update({
            'rgb_cutoff': 0.7,
            'correct_and_accepted_pct': float(np.mean(correct & accepted)*100),
            'wrong_and_accepted_pct': float(np.mean(~correct & accepted)*100),
            'rejected_pct': float(np.mean(~accepted)*100),
        })
    return row


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--cohort', choices=['all', 'selected20'], default='all')
    p.add_argument('--references-per-brand', type=int, default=1)
    p.add_argument('--max-tests-per-brand', type=int, default=5,
                   help='0 evaluates every remaining distinct image')
    p.add_argument('--seed', type=int, default=42)
    p.add_argument('--reference-csv', default='dataset/expand277.csv')
    p.add_argument('--target-root', default='../../../data/targetlist')
    p.add_argument('--weights', default='finetune277_models/final.pdparams')
    p.add_argument('--output', default=None)
    args = p.parse_args()
    if args.references_per_brand < 1 or args.max_tests_per_brand < 0:
        p.error('References must be >= 1 and maximum tests must be >= 0.')
    os.chdir(str(Path(__file__).resolve().parent))
    out = Path(args.output or ('brand_evaluation_' + args.cohort)).resolve()
    out.mkdir(parents=True, exist_ok=True)
    print('Preparing disjoint references and held-out existing images...', flush=True)
    refs, tests, coverage, unreadable = create_split(
        Path(args.reference_csv), Path(args.target_root).resolve(), args.cohort,
        args.references_per_brand, args.max_tests_per_brand, args.seed)
    if refs.empty or tests.empty:
        raise RuntimeError('No usable reference/test split. Check the CSV and image paths.')
    refs.to_csv(out / 'reference_manifest.csv', index=False)
    tests.to_csv(out / 'test_manifest.csv', index=False)
    coverage.to_csv(out / 'dataset_coverage.csv', index=False)
    print('References:', len(refs), '| candidate brands:', refs.brand.nunique(),
          '| held-out queries:', len(tests), '| tested brands:', tests.brand.nunique(),
          '| unreadable CSV entries:', unreadable, flush=True)

    # Import the exact feature implementations used in the previous component experiment.
    from eval_involution_components import (
        APWGFeature, RGB_TRANSFORM, GRAY_TRANSFORM, build_feature_extractor,
        extract_involution_features, handcrafted_features, hog_feature, hsv_feature,
    )
    model = build_feature_extractor(args.weights)
    query_brands = tests.brand.to_numpy()
    ref_brands = refs.brand.to_numpy()
    rows = []
    scores_by_view = {}
    views = [('RGB Involution', RGB_TRANSFORM), ('Grayscale Involution', GRAY_TRANSFORM)]
    for name, transform in views:
        print('Evaluating:', name, flush=True)
        rf = extract_involution_features(APWGFeature(refs.copy(), transform), model)
        qf = extract_involution_features(APWGFeature(tests.copy(), transform), model)
        same, best, correct = evaluate_view(qf, rf, query_brands, ref_brands)
        rows.append(summarize_view(name, same, best, correct, query_brands))
        scores_by_view[name] = same
        del rf, qf
    for name, fn in [('HOG', hog_feature), ('HSV', hsv_feature)]:
        print('Evaluating:', name, flush=True)
        rf = handcrafted_features(refs.logo_path.tolist(), fn)
        qf = handcrafted_features(tests.logo_path.tolist(), fn)
        same, best, correct = evaluate_view(qf, rf, query_brands, ref_brands)
        rows.append(summarize_view(name, same, best, correct, query_brands))
        scores_by_view[name] = same
        del rf, qf
    summary = pd.DataFrame(rows)
    summary.to_csv(out / 'component_summary.csv', index=False, float_format='%.6f')
    delta = scores_by_view['Grayscale Involution'] - scores_by_view['RGB Involution']
    paired = {
        'mean_gray_minus_rgb': float(np.mean(delta)),
        'median_gray_minus_rgb': float(np.median(delta)),
        'gray_higher_count': int(np.sum(delta > 1e-6)),
        'rgb_higher_count': int(np.sum(delta < -1e-6)),
        'approximately_equal_count': int(np.sum(np.abs(delta) <= 1e-6)),
    }
    metadata = {
        'evaluation': 'Closed-set matching on existing held-out logo images; no generated modifications',
        'cohort': args.cohort, 'seed': args.seed,
        'references_per_brand_requested': args.references_per_brand,
        'max_tests_per_brand': args.max_tests_per_brand,
        'candidate_brands': int(refs.brand.nunique()), 'tested_brands': int(tests.brand.nunique()),
        'reference_images': len(refs), 'test_images': len(tests), 'unreadable_entries': unreadable,
        'paired_comparison': paired,
        'limitations': 'No exact decoded-pixel duplicates across split; near-duplicates and prior training overlap are not excluded. No website detection or false positive rates measured. No controlled attribute modifications or fusion validation.',
    }
    (out / 'run_summary.json').write_text(json.dumps(metadata, indent=2) + '\n', encoding='utf-8')
    print('\n', summary.to_string(index=False), '\n', json.dumps(metadata, indent=2), sep='')
    print('\nSaved report files in:', out)


if __name__ == '__main__':
    main()
