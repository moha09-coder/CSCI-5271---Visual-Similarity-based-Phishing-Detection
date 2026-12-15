# VisualPhishNet

## 1. Attack

A phishing page copies the look of a real brand's login page and is put on a domain the attacker owns. The paper also tests attacks on the logo: `perturbated_dataset` (585 pages with small changes people can barely see) and `visible_dataset2` (7,346 pages with visible changes like recoloring, moving or replacing the logo).

## 2. Why it works

People judge a website by how it looks, and a new domain won't be on a blocklist yet. Visual detectors only know the page designs in their reference list, so changing the logo or layout can get a page past them.

## 3. How the current detector behaves

The way VisualPhishNet works is by turning the page's screenshot into a feature vector and comparing it with its reference screenshots of 277 brands. If the closest one is within a distance of 1.0 the page is labelled phishing with that screenshot's brand. It never looks at the URL or HTML.

The authors have two reference lists, base (`merge277`, 9,530 screenshots) and extended (`merge277_new`, 9,633), which adds newer screenshots of the same brands. The model is the same for both, only the list it compares against changes. Table 3 of the paper uses base, Tables 8 and 9 use extended, and Table 4 doesn't say but our extended run matches it exactly. VisualPhishNet barely changes between the two (Table 2), so we use base for everything below.

| Dataset | Pages | Flagged | What it means |
|---|---|---|---|
| `phishing4190` (phishing) | 4,190 | 1,267 (30.2%) | caught, right brand on 686 |
| `archive100` (benign) | 2,500 | 329 (13.2%) | false alarms |
| `crawl_benign` (benign brand login pages) | 110 | 27 (24.5%) | false alarms |
| `perturbated_dataset` | 585 | 151 (25.8%) | still caught |
| `visible_dataset2` | 7,346 | 1,724 (23.5%) | still caught |

The paper reports 1,418 caught on `phishing4190`, however the authors' own result file gives 1,267 which matches ours.

## 4. What weakness we found

It flags the brands' real websites since it never checks the domain. 10 of the 27 false alarms on `crawl_benign` were matched to the page's own brand, like Wells Fargo, Chase and Netflix.

It also misses most phishing. It catches 77% of Wells Fargo and PayPal pages but only 15% to 30% of Facebook, Microsoft and DHL, which are 52% of `phishing4190`. The attacks barely change its results because it doesn't catch much to begin with.

## 5. What we changed

I added the same domain check Phishpedia uses. If the matched brand owns the page's domain the flag is dropped. It runs on a finished result file so there is no retraining. One limit is that it only compares the name part of the domain, so `paypal.tk` would pass as PayPal.

## 6. How the improved system behaves

| Dataset | Before | After the domain check |
|---|---|---|
| `crawl_benign` false alarms | 27 (24.5%) | 17 (15.5%) |
| `archive100` false alarms | 329 (13.2%) | 267 (10.7%) |
| `phishing4190` caught | 1,267 | 1,266 |

The other two datasets have no domain so they don't change. 16 of the 17 false alarms left are matched to a different brand, so the domain check can't remove them. With the extended list `crawl_benign` goes from 30 to 15.

## 7. Conclusion

VisualPhishNet is weak on its own. The domain check is a cheap fix that removes over a third of the false alarms on brand login pages for one phishing page. It is most useful as an extra vote next to the logo based detectors.
