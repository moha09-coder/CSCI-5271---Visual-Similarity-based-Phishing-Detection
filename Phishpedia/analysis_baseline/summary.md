# Phishpedia results

Logo-match cutoff: **0.83**. Near-miss band: 0.73 to 0.83.

## 1. Baseline (unedited pages)

| Metric | Value |
|---|---|
| Phishing pages caught (detection rate) | 79/100 (79.0%) |
| Benign pages wrongly flagged (false-positive rate) | 6/36 (16.7%) |
| Phishing pages with a logo found | 99/100 (99.0%) |
| Precision / Recall / F1 | 0.929 / 0.790 / 0.854 |

## 3. Why Phishpedia missed phishing pages

| edit_type   |   low_similarity |   near_miss (within 0.1 of cutoff) |   no_logo_detected |
|:------------|-----------------:|-----------------------------------:|-------------------:|
| clean       |               15 |                                  5 |                  1 |

*no_logo_detected*: the logo detector found nothing. *near_miss*: a logo was matched to a brand, but the score fell just under the cutoff. *low_similarity*: the best match was far from any known brand (often the target brand is not in the reference list, or the wrong region was picked as the logo). Open the screenshots for a sample of each to confirm.

## 4. Non-visual red flags on the pages Phishpedia missed

If most misses have a URL/HTML red flag, but few benign pages do, a URL/HTML detector could catch what the visual detector misses. Benign rates are shown so the comparison is fair.

| Red flag | Missed phishing, clean | Missed phishing, all edits | Benign pages |
|---|---|---|---|
| ip_address_host | 1/21 (4.8%) | 1/21 (4.8%) | 0/36 (0.0%) |
| at_sign_in_url | 0/21 (0.0%) | 0/21 (0.0%) | 0/36 (0.0%) |
| no_https | 8/21 (38.1%) | 8/21 (38.1%) | 0/36 (0.0%) |
| free_hosting | 1/21 (4.8%) | 1/21 (4.8%) | 0/36 (0.0%) |
| cheap_tld | 0/21 (0.0%) | 0/21 (0.0%) | 0/36 (0.0%) |
| many_subdomains_or_hyphens | 5/21 (23.8%) | 5/21 (23.8%) | 0/36 (0.0%) |
| brand_name_outside_domain | 14/21 (66.7%) | 14/21 (66.7%) | 2/36 (5.6%) |
| lookalike_domain | 0/21 (0.0%) | 0/21 (0.0%) | 0/36 (0.0%) |
| form_posts_offsite | 2/21 (9.5%) | 2/21 (9.5%) | 0/36 (0.0%) |
| any_red_flag | 17/21 (81.0%) | 17/21 (81.0%) | 2/36 (5.6%) |

The `password_field` flag is reported in failures.csv but not counted above, since real login pages have one too.
