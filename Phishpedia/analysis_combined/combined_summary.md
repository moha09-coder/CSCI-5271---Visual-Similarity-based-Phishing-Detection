# Phishpedia combined with URL/HTML red flags

Logo-match threshold 0.83. 'Near-miss logo' = similarity of at least 0.73. Red flags exclude `password_field`, since real login pages have one too. Edited pages reuse their unedited page's flags, because the edits change only the screenshot.

## 1. Unedited pages

| Rule | Phishing caught | Benign wrongly flagged | Precision | Recall | F1 |
|---|---|---|---|---|---|
| Phishpedia alone | 79/100 (79.0%) | 6/36 (16.7%) | 0.929 | 0.790 | 0.854 |
| Red flags alone (1+ flag) | 72/100 (72.0%) | 2/36 (5.6%) | 0.973 | 0.720 | 0.828 |
| Phishpedia OR 1+ flag | 96/100 (96.0%) | 6/36 (16.7%) | 0.941 | 0.960 | 0.950 |
| Phishpedia OR 2+ flags | 92/100 (92.0%) | 6/36 (16.7%) | 0.939 | 0.920 | 0.929 |
| Phishpedia OR (near-miss logo AND 1+ flag) | 83/100 (83.0%) | 6/36 (16.7%) | 0.933 | 0.830 | 0.878 |
| Phishpedia AND 1+ flag (veto) | 55/100 (55.0%) | 2/36 (5.6%) | 0.965 | 0.550 | 0.701 |

## 2. Phishing caught after logo edits

Benign pages are not edited, so each rule's false-positive rate is the same as in table 1.

| Rule | clean | remove | recolor | resize |
|---|---|---|---|---|
| Phishpedia alone | 79/100 (79.0%) | 3/92 (3.3%) | 14/99 (14.1%) | 79/99 (79.8%) |
| Red flags alone (1+ flag) | 72/100 (72.0%) | 66/92 (71.7%) | 71/99 (71.7%) | 71/99 (71.7%) |
| Phishpedia OR 1+ flag | 96/100 (96.0%) | 67/92 (72.8%) | 74/99 (74.7%) | 94/99 (94.9%) |
| Phishpedia OR 2+ flags | 92/100 (92.0%) | 36/92 (39.1%) | 45/99 (45.5%) | 92/99 (92.9%) |
| Phishpedia OR (near-miss logo AND 1+ flag) | 83/100 (83.0%) | 10/92 (10.9%) | 32/99 (32.3%) | 80/99 (80.8%) |
| Phishpedia AND 1+ flag (veto) | 55/100 (55.0%) | 2/92 (2.2%) | 11/99 (11.1%) | 56/99 (56.6%) |

## 3. Phishing pages Phishpedia missed that the combination caught

| Rule | clean | remove | recolor | resize |
|---|---|---|---|---|
| Phishpedia OR 1+ flag | 17/21 (81.0%) | 64/89 (71.9%) | 60/85 (70.6%) | 15/20 (75.0%) |
| Phishpedia OR 2+ flags | 13/21 (61.9%) | 33/89 (37.1%) | 31/85 (36.5%) | 13/20 (65.0%) |
| Phishpedia OR (near-miss logo AND 1+ flag) | 4/21 (19.0%) | 7/89 (7.9%) | 18/85 (21.2%) | 1/20 (5.0%) |

## 4. Phishpedia's false positives under each rule

| Site | Phishpedia alone | Red flags alone (1+ flag) | Phishpedia OR 1+ flag | Phishpedia OR 2+ flags | Phishpedia OR (near-miss logo AND 1+ flag) | Phishpedia AND 1+ flag (veto) |
|---|---|---|---|---|---|---|
| https://login.microsoftonline.com/common/oaut | flagged | flagged | flagged | flagged | flagged | flagged |
| https://onlinebanking.usbank.com/auth/login/ | flagged | flagged | flagged | flagged | flagged | flagged |
| https://store.steampowered.com/login/ | flagged | cleared | flagged | flagged | flagged | cleared |
| https://www.bing.com/ | flagged | cleared | flagged | flagged | flagged | cleared |
| https://www.yahoo.com/ | flagged | cleared | flagged | flagged | flagged | cleared |
| https://www.youtube.com/ | flagged | cleared | flagged | flagged | flagged | cleared |

## Notes

- The rules were chosen in advance and not tuned on these results, but they are tested on the same small dataset they describe. Treat the numbers as evidence that combining helps, not as a measured detection rate for a deployed system.
- The red flags are simple keyword and URL rules, not a trained URL/HTML detector.