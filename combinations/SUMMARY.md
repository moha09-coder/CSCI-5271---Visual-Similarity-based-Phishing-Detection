# Combining the detectors

## 1. Problem

Every detector has a weakness. None of them catch most phishing while keeping false alarms low.

## 2. Why combining could work

The detectors look at different things (logo, screenshot, URL, HTML) so they don't all fail on the same pages. Every combination is scored from each model's existing results, so nothing has to be rerun.

## 3. How each detector does on its own

Caught is the average over the three phishing datasets and false alarms is the average over the two benign datasets.

| Detector | Caught (avg) | False alarms (avg) |
|---|---|---|
| Involution | 60.1% | 4.6% |
| Phishpedia | 53.8% | 11.2% |
| PhishIntention | 27.2% | 0.9% |

PhishZoo, VisualPhishNet and EMD can't be used alone since they can't judge every type of page.

## 4. What we found

I split the data into three input types.

| Type | What the input is | Where it occurs |
|---|---|---|
| A | Full page screenshot with a domain | `phishing4190` (2,882), `archive100` (1,112), `crawl_benign` (110) |
| B | Logo only image | `phishing4190` (1,308), `archive100` (1,388) |
| C | Full page screenshot with no HTML or domain | `perturbated_dataset` (585), `visible_dataset2` (7,346) |

These are the types each model can judge.

| Model | What it needs | A | B | C |
|---|---|---|---|---|
| Phishpedia | A detected logo | ✓ | ✓ | ✓ |
| PhishIntention | A detected logo and a login page | ✓ | ✓ | ✓ |
| Involution | A detected logo | ✓ | ✓ | ✓ |
| PhishZoo | Brand keywords in the HTML or URL | ✓ | ✓ | ✗ |
| VisualPhishNet | A full page screenshot | ✓ | ✗ | ✓ |
| EMD | A full page screenshot | ✓ | ✗ | ✓ |

If a model can't judge a page it doesn't vote. A set of models only counts if every type has at least one model that can judge it, which leaves 59 of the 63 possible sets.

## 5. What we did

I tried two voting methods on every valid set, with the domain check applied to every model's vote.

| Method | Flag the page when |
|---|---|
| Majority | more models say phishing than not, with a tie counting as phishing or benign |
| k of n | at least k of the models say phishing |

Together with the three single detectors that is 299 rules.

## 6. Results

| Rule | Caught (avg) | False alarms (avg) |
|---|---|---|
| Phishpedia + PhishIntention + Involution, 2 of 3 | 49.6% | 2.3% |
| Phishpedia + PhishIntention + Involution + VisualPhishNet, 2 of 4 | 55.4% | 3.6% |
| Involution alone | 60.1% | 4.6% |
| PhishIntention + Involution, 1 of 2 | 62.4% | 4.6% |
| All but PhishZoo, 2 of 5 | 63.3% | 8.2% |
| Phishpedia + PhishIntention + Involution, majority (tie = phishing) | 66.9% | 11.3% |
| Phishpedia + PhishIntention + Involution, 1 of 3 | 71.2% | 13.5% |

PhishIntention or Involution catches 291 more phishing pages than Involution alone with the same false alarms. 26 of the 299 rules are best trade-offs, and 19 of those are k of n.

## 7. Conclusion

k of n is the best way to combine them that we have tried so far. A first test of learned combiners caught more at the same false alarm rate, however it only used two datasets so it needs more testing.
