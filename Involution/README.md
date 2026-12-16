# Involution: Visual Phishing Detection Robustness

**Component analysis, large scale logo matching and learned score fusion**

Mayank Sankhla | University of Minnesota | CSCI 5271, Computer Security | Fall 2026

This repository documents my individual contribution to a group research project reproducing and evaluating visual similarity based phishing detectors. It extends the Involution logo matcher with complementary visual representations and investigates whether their combination improves brand identification. The original pretrained network is kept unchanged.

## Results at a glance

| Metric | Result |
|---|---:|
| Reference brands | 277 |
| Evaluated query brands | 275 |
| Held out logo images in full dataset evaluation | 2,687 |
| Query/reference comparisons | 744,299 |
| RGB top-1 accuracy (full dataset) | 66.21% |
| At least one component correct (full dataset) | 71.42% |
| Learned fusion top-1 accuracy (separate test split) | 64.33% |
| RGB top-1 accuracy (same test split) | 64.14% |
| Learned fusion brand averaged accuracy (same test split) | 69.39% |

The full dataset and fusion test split are different evaluation populations. The 71.42% value is oracle selection coverage, not achieved fusion accuracy. These experiments measure logo matching, not end to end website phishing detection.

## Research motivation

The original Involution pipeline extracts a logo from a webpage screenshot using Faster R-CNN, generates a learned visual embedding, and compares that embedding with reference logos using cosine similarity. The original evaluation uses a matching threshold of 0.7 [1]. Our experiments begin with cropped logos and do not evaluate the screenshot localization stage.

Logos differ in the visual cues they emphasize: Apple illustrates distinctive contours, Mastercard color and geometry, Facebook an icon and color, Chase lettering and geometry, and Google typography and multiple colors. These are illustrative examples, not measured claims about individual human recognition. A single embedding captures overlapping visual properties, making it difficult to attribute a low similarity score to a particular change. Our hypothesis is that separate representations expose complementary evidence and may improve matching robustness.

```mermaid
flowchart LR
 A[Logo crop] --> B[RGB Involution]
 A --> C[Grayscale Involution]
 A --> D[HOG]
 A --> E[HSV histogram]
 B --> F[Compare with same reference candidate]
 C --> F
 D --> F
 E --> F
 F --> G[Learned weighted score]
 G --> H[Rank candidate brands]
```

## Experiment 1: Controlled logo comparisons

Selected offline logo comparisons investigate sensitivity to visual properties. In the Chase Personal Banking case study, a single original reference logo is used for all variants. This controls reference choice but does not measure multiclass accuracy. Font and shape changes may affect more than one visual property.

| Chase variant | Original RGB similarity |
|---|---:|
| Original | 1.000 |
| Shape | 0.920 |
| Text | 0.707 |
| Font | 0.678 |
| Red | 0.613 |
| Green | 0.705 |
| Purple | 0.613 |
| Black | 0.744 |

![Controlled logo similarity](figures/01_chase_controlled_similarity.png)

Supporting Facebook comparisons also showed sensitivity to color and typography. The exact effect varies with the reference image and transformation; these selected examples cannot establish a universal ordering of component importance.

## Experiment 2: Separate visual representations

| Representation | Purpose |
|---|---|
| RGB Involution | Learned overall visual appearance |
| Grayscale Involution | Learned appearance with reduced dependence on hue |
| HOG | Local gradient orientations and structural information |
| HSV | Color distribution histogram |

These representations overlap in the information they capture; they are not an exact decomposition of color, shape and text. Grayscale and HOG remain sensitive to luminance and contrast.

In the controlled Chase case study, mean RGB similarity across four recolored samples was 0.669, versus 0.857 for grayscale. HOG averaged 0.751 and HSV approximately 0.00014. This demonstrates differences in representation response, not a validated detection improvement.

![Chase component comparison](figures/02_chase_component_similarity.png)

## Experiment 3: Full dataset evaluation

The `expand277` reference collection from PhishingEval [1] was split using seed 42, with one reference per candidate brand and all remaining distinct available images as queries. Exact decoded pixel duplicates across the split were excluded. Two brands had no eligible query image. Near duplicates and possible overlap with the original model training data were not excluded. This evaluates existing logo variations, not generated attribute modifications across all brands.

| Component | Mean correct brand similarity | Standard deviation | Top-1 accuracy | Macro top-1 accuracy |
|---|---:|---:|---:|---:|
| RGB | 0.5714 | 0.2017 | 66.21% | 70.71% |
| Grayscale | 0.5860 | 0.2076 | 65.09% | 69.80% |
| HOG | 0.4649 | 0.1696 | 13.58% | 15.38% |
| HSV | 0.2990 | 0.3647 | 11.87% | 14.27% |

Top-1 accuracy counts queries for which the highest scoring reference has the correct brand. Macro accuracy averages per-brand accuracies equally. Grayscale scores the correct brand higher for 1,739 queries (64.72%), RGB higher for 906 (33.72%), and approximately equal for 42 (1.56%). The mean paired increase is 0.0146. Greater correct brand similarity does not necessarily imply better ranking against other brands.

![Component accuracy](figures/03_component_accuracy.png)
![Paired similarity comparison](figures/04_rgb_grayscale_comparison.png)

At the original RGB threshold, 792 queries (29.48%) were correctly identified and accepted, 19 (0.71%) incorrectly identified and accepted, and 1,876 (69.82%) rejected. Incorrect acceptance here is not a benign website false positive rate.

![Threshold outcomes](figures/09_rgb_threshold_outcomes.png)

## Experiment 4: Component overlap

We compare the correctness of each representation on the same 2,687 queries.

| Component | Correct | Exclusively correct (other three failed) |
|---|---:|---:|
| RGB | 1,779 | 95 |
| Grayscale | 1,749 | 72 |
| HOG | 365 | 13 |
| HSV | 319 | 44 |

RGB and grayscale both succeed on 1,666 queries. Grayscale succeeds on 83 where RGB fails, while RGB succeeds on 113 where grayscale fails. HOG succeeds on 13 where both fail; HSV succeeds on 44 where both fail. These latter groups do not overlap.

![Exclusive contributions](figures/05_exclusive_component_contribution.png)

| Oracle selection among representations | Correct queries | Coverage |
|---|---:|---:|
| RGB alone | 1,779 | 66.21% |
| RGB or grayscale | 1,862 | 69.30% |
| RGB, grayscale or HOG | 1,875 | 69.78% |
| Any of four | 1,919 | 71.42% |
| None correct | 768 | 28.58% |

![Oracle coverage](figures/06_oracle_coverage.png)

The additional 140 cases (+5.21 percentage points) establish complementary predictions, but an oracle knows the true label and cannot be implemented directly. This is neither measured fusion accuracy nor a mathematical upper bound on score fusion, which can rank a candidate first even when no individual component does.

## Experiment 5: Learned fusion

For the same query and reference candidate, we learn nonnegative coefficients using conditional multinomial logistic regression with L2 regularization and brand balanced loss. Normalized coefficients sum to one. The objective ranks the correct candidate among all 277 references; the original neural network is not retrained.

$$S = w_1 S_{RGB} + w_2 S_{Gray} + w_3 S_{HOG} + w_4 S_{HSV}$$

The query brands are disjoint across partitions (seed 42). All 277 candidate references remain available in every partition; this is not an evaluation on brands absent from the reference collection or necessarily absent from original network training.

| Split | Query brands | Queries |
|---|---:|---:|
| Train | 165 | 1,588 |
| Validation | 55 | 572 |
| Test | 55 | 527 |

Regularization was selected by validation macro accuracy from 0.01, 0.001 and 0.0001. The selected value is 0.001 (validation macro accuracy 70.15%). The selected weights are frozen for test evaluation.

| Component | Normalized weight |
|---|---:|
| RGB | 0.5258768841 |
| Grayscale | 0.3776660392 |
| HOG | 0.0000000000 |
| HSV | 0.0964570767 |

![Learned weights](figures/07_learned_weights.png)

### Held out test results

| Configuration | Top-1 accuracy | Macro top-1 accuracy |
|---|---:|---:|
| RGB | 64.14% | 67.61% |
| Grayscale | 61.48% | 64.52% |
| HOG | 12.14% | 13.08% |
| HSV | 13.09% | 16.05% |
| Equal fusion | 47.25% | 53.04% |
| Learned fusion | 64.33% | 69.39% |

![Held out fusion results](figures/08_heldout_fusion_accuracy.png)

The learned model improves top-1 accuracy by 0.19 percentage points (one additional correct query) and macro accuracy by 1.78 percentage points over RGB on the same test split. Equal weights reduce performance substantially. HOG receives zero weight in this particular global model despite its unique successes in the full dataset. HSV receives a positive weight, but this alone does not establish a causal improvement from HSV; an ablation is needed. Statistical significance and robustness of the improvement across other splits remain unestablished.

## Conclusions and next steps

Separate representations provide measurable complementary predictions. However, global linear fusion only modestly improves matching in this experiment. Fixed weights may not exploit the varying usefulness of each representation across logos. Adaptive fusion, component ablations, repeated brand grouped splits, and evaluation on separate controlled modifications and benign data are future research directions, not completed results.

## Repository organization

```text
Involution/
├── README.md
├── CITATION.cff
├── .gitignore
├── environment.yml
├── requirements.txt
├── generate_figures.py
├── src/                     # Four research scripts and upstream dependencies
├── data/                    # Local manifests (review before publication)
├── licenses/                # Upstream license
├── models/                  # Learned coefficients; local pretrained checkpoint
├── results/
│   ├── brand_evaluation_all/
│   ├── brand_evaluation_selected20/
│   ├── component_overlap_all/
│   ├── controlled_experiments/
│   └── fusion_evaluation_all/
├── figures/                 # Nine PNG and SVG charts
└── docs/                    # Report and presentation when approved
```

| Research script in `src/` | Purpose |
|---|---|
| `eval_involution_components.py` | Four component feature extraction |
| `batch_involution_brand_eval.py` | Dataset split and aggregate evaluation |
| `compare_involution_components.py` | Individual prediction overlap and score caching |
| `train_involution_fusion.py` | Cached score alignment, coefficient fitting and evaluation |

The original architecture, preprocessing and utilities are upstream dependencies, not newly authored models. Some historical evaluator CSV names are reused between runs; the controlled summary above records the observed results rather than asserting every variant is preserved in the final CSV files.

## Environment and reproduction

Original experiments used Windows 11, WSL2 Ubuntu, Python 3.8.20 and PaddlePaddle 3.0.0. The existing dependency files are starting compatibility specifications, not an exact verified lockfile. Python 3.8 is end of life; isolate this historical environment.

```bash
conda env create -f environment.yml
conda activate env_involution
python -c 'import paddle; paddle.utils.run_check()'
```

The scripts were executed inside the upstream PhishingEval directory layout, not as a standalone installed package. Obtain the original implementation, reference collection and checkpoint from the authors' resources, subject to their terms. Keep the original directory layout and use the research scripts from `src/` alongside the upstream evaluator. The expected working directory is `PhishingEval/code/Involution/involution_paddlepaddle`, with `dataset/expand277.csv`, `finetune277_models/final.pdparams`, and `../../../data/targetlist/expand277` available.

For an authorized local dataset, the recorded aggregate and overlap evaluations use:

```bash
python batch_involution_brand_eval.py --cohort all --max-tests-per-brand 0
python compare_involution_components.py
```

The overlap script stores scores in `component_overlap_all/candidate_scores.npz` with shape `(2687, 277, 4)` for the recorded split. Reuse the cache instead of repeating inference. For the updated training script, run from the same upstream working directory with the matching original manifests:

```bash
mkdir -p fusion_evaluation_all
cp component_overlap_all/candidate_scores.npz fusion_evaluation_all/
python train_involution_fusion.py
```

The updated trainer verifies candidate order, query labels, paths and target indices before using the cache. If paths have changed, regenerate the cache and manifests together rather than bypassing the checks. The historical score cache and private manifests are kept local by default. Standalone portability and a fresh installation have not been independently tested.

The charts can be regenerated with `python generate_figures.py` from the repository root. The chart script uses recorded summary values rather than rerunning inference. Matplotlib is required for figures.

## Limitations and responsible use

- This is an offline, closed set brand matching study, not a deployed phishing detector.
- Website detection rates, benign false positive rates, human persuasion and robustness of the trained fusion against deliberate modifications were not measured.
- The original 0.7 threshold is not calibrated for the fused score.
- Near duplicates, original network training overlap and uncertainty across random splits remain limitations.
- Keep raw datasets, modified brand assets, private paths, and pretrained checkpoints out of public commits until applicable permissions are verified. The upstream repository includes CC0 1.0 Universal, which does not waive third party rights, trademarks or patents. Preserve upstream notices and obtain permission before sharing group materials.

## References and attribution

[1] Fujiao Ji, Kiho Lee, Hyungjoon Koo, Wenhao You, Euijin Choo, Hyoungshick Kim, and Doowon Kim. 2025. *Evaluating the Effectiveness and Robustness of Visual Similarity-based Phishing Detection Models*. 34th USENIX Security Symposium, pp. 3201–3220. [Paper](https://arxiv.org/abs/2405.19598) · [Project website](https://moa-lab.net/evaluation-visual-similarity-based-phishing-detection-models/) · [Associated resources](https://zenodo.org/records/14668190).

This repository documents Mayank Sankhla's individual course research contribution. The original Involution model and PhishingEval resources are credited to their respective authors. See `CITATION.cff` for citation metadata and `licenses/PhishingEval-LICENSE` for the upstream license. No new license is asserted for third party material.
