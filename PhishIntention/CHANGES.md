# Changes from the original PhishingEval code

**The model code in `model/` (reproduce_phishintention) is unmodified** — byte-for-byte the
authors' release. All our code is additive, in `src/`. You do not need to edit anything to run.

## Our additions (`src/`)
| File | What it is |
|---|---|
| `phishintention.py` | Thin wrapper around the authors' `eval_phishintention.py`: loads the pipeline once, exposes a `PhishIntention` class and a CLI. Same decision logic as the paper (AWL detector → HTML/CRP login check → OCR-Siamese logo match @ 0.83 → domain check), plus the TLD-aware domain fix (`--domain-check allowlist`). |
| `domain_allowlist.py` | **The fix.** TLD-aware official-domain check that closes the `brand.top` bypass (see REPORT.md §2). |
| `eval_components.py` | Before/after evaluation of the fix on the attack set. |
| `attacks.py` | Runs the detector on perturbed copies of pages it caught (paper-style logo edits + whole-page transforms). |
| `attacks_novel.py` | Attacks the paper never evaluated (see `datasets/adversarial`). |
| `perturb.py`, `perturb2.py` | The transform libraries (paper-style / whole-page, and the novel set). |
| `awl_boxes.py` | Helper to dump the AWL logo box per page (used to build attack-sample lists). |
| `analyze.py` | Summarises the result CSVs. |

## Two version-safe shims inside `src/phishintention.py`
Both are no-ops on the authors' pinned env (torch 1.9) and only activate on newer stacks, so the
model code stays untouched:

1. **`torch.load` weights_only** — torch ≥ 2.6 defaults `weights_only=True`, which refuses the
   pickled checkpoints. We force `weights_only=False` **only when the running torch supports the
   argument** (`inspect.signature` check). On torch 1.9 the kwarg does not exist, so nothing changes.
2. **tldextract offline** — we build `tldextract.TLDExtract(suffix_list_urls=())` so the domain
   check uses the bundled public-suffix snapshot and needs no network at import. Harmless online.

## Paths
The wrapper resolves everything relative to the package (`model/`, `.cache/`, and `data/` via the
`PE_DATA` env var) so it runs from any directory with no hardcoded paths.

## The TLD-aware domain fix (PhishNet)
See REPORT.md §2 for the bug we found and fixed and the full before/after results. Result CSVs are in results/.
