# Phishpedia results

Logo-match cutoff: **0.83**. Near-miss band: 0.73 to 0.83.

## 1. Baseline (unedited pages)

| Metric | Value |
|---|---|
| Phishing pages caught (detection rate) | 79/100 (79.0%) |
| Benign pages wrongly flagged (false-positive rate) | 6/36 (16.7%) |
| Phishing pages with a logo found | 99/100 (99.0%) |
| Precision / Recall / F1 | 0.929 / 0.790 / 0.854 |

## 2. Detection after logo edits (same pages before and after)

Each row compares the edited pages with the *same* pages unedited, so the difference is caused by the edit alone.

| Edit | Pages | Caught before edit | Caught after edit | Change |
|---|---|---|---|---|
| remove | 92 | 72/92 (78.3%) | 3/92 (3.3%) | -75.0 pts |
| recolor | 99 | 79/99 (79.8%) | 14/99 (14.1%) | -65.7 pts |
| resize | 99 | 79/99 (79.8%) | 79/99 (79.8%) | +0.0 pts |

## 3. Why Phishpedia missed phishing pages

| edit_type   |   low_similarity |   near_miss (within 0.1 of cutoff) |   no_logo_detected |
|:------------|-----------------:|-----------------------------------:|-------------------:|
| clean       |               15 |                                  5 |                  1 |
| recolor     |               53 |                                 32 |                  0 |
| remove      |               52 |                                  7 |                 30 |
| resize      |               18 |                                  2 |                  0 |

*no_logo_detected*: the logo detector found nothing. *near_miss*: a logo was matched to a brand, but the score fell just under the cutoff. *low_similarity*: the best match was far from any known brand (often the target brand is not in the reference list, or the wrong region was picked as the logo). Open the screenshots for a sample of each to confirm.

## 4. Non-visual red flags on the pages Phishpedia missed

If most misses have a URL/HTML red flag, but few benign pages do, a URL/HTML detector could catch what the visual detector misses. Benign rates are shown so the comparison is fair.

| Red flag | Missed phishing, unedited | Missed phishing, unedited + edited | Benign pages |
|---|---|---|---|
| ip_address_host | 1/21 (4.8%) | 6/215 (2.8%) | 0/36 (0.0%) |
| at_sign_in_url | 0/21 (0.0%) | 0/215 (0.0%) | 0/36 (0.0%) |
| no_https | 8/21 (38.1%) | 94/215 (43.7%) | 0/36 (0.0%) |
| free_hosting | 1/21 (4.8%) | 7/215 (3.3%) | 0/36 (0.0%) |
| cheap_tld | 0/21 (0.0%) | 12/215 (5.6%) | 0/36 (0.0%) |
| many_subdomains_or_hyphens | 5/21 (23.8%) | 32/215 (14.9%) | 0/36 (0.0%) |
| brand_name_outside_domain | 14/21 (66.7%) | 102/215 (47.4%) | 2/36 (5.6%) |
| lookalike_domain | 0/21 (0.0%) | 9/215 (4.2%) | 0/36 (0.0%) |
| form_posts_offsite | 2/21 (9.5%) | 16/215 (7.4%) | 0/36 (0.0%) |
| any_red_flag | 17/21 (81.0%) | 156/215 (72.6%) | 2/36 (5.6%) |

The `password_field` flag is reported in failures.csv but not counted above, since real login pages have one too.
