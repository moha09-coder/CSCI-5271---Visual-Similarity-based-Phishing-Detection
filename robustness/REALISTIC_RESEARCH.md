# How real adversaries visually trick users (and evade detectors): research grounding

Purpose: ground the "realistic manipulation" experiments (v2) in what phishers actually do, from
academic work and industry threat reports. The governing criterion, stated by LogoMorph and confirmed
by their user study: **a manipulation is realistic only if it preserves the brand's perceived identity
to a human victim while changing enough to evade the detector.** Degradations that make the page look
broken (heavy blur, pixelation, large rotation, noise) are self-defeating and are excluded here.

## Primary academic sources

### LogoMorph - Hao, Diwan, Wang et al., "It Doesn't Look Like Anything to Me", USENIX Security 2024
The central reference. Thesis: detectors treat the logo as an invariant brand marker; that marker can
be changed while preserving semantics. Methods:
- **Text-logo attack (the main human-invisible attack):** re-render the brand wordmark in an
  *alternative but visually similar font*, **preserving spelling, color, capitalization, and spacing**.
  Font pool = 2,556 fonts (2,029 Google open-source + 527 real brand-logo fonts). Pick fonts whose OCR
  (ASTER) embedding cosine-similarity to the original is below the detector threshold (~0.83); attack
  fonts at cosine ~0.86 and ~0.79 both bypass detection. 11/15 text-logo brands had >100 bypassing fonts.
- **Additional text variants:** change capitalization, bold/italic, and **letter spacing** - each
  enlarges the pool of bypassing fonts.
- **Image-logo attack:** a diffusion model generates style-preserving variants (large pixel change,
  same perceived logo). We approximate this with the brand's *own* alternate logos (see below).
- **Placement:** the adversarial logo is put back in the exact original position with matching
  background - identical to how we composite.
- **User study (n=150):** adversarial phishing pages were detected by humans at **TPR 0.59** (vs 0.45
  for unperturbed) - i.e. the manipulations do NOT alert users. This is the evidence that these attacks
  are realistic, and the reason we exclude degradation attacks.

### Ji et al., USENIX Security 2025 (the paper we analyze) - real-world taxonomy (Table 12)
From 451k real phishing pages, logo manipulations actually observed in the wild (realistic by
definition). The human-plausible ones we adopt: ColorReplace (L4), Re-position (L7), **Outdated** (L8,
an old/variant of the brand's own logo), **CaseConversion** (L9), **TextAsLogo** (L10), **FontReplace**
(L13), **LogoAddText** (L16), **Shape** (L15), **Language** (L22, brand name in another script),
BrokenImage/partial (L3), Integration with another visual (L6). (Elimination/Replacement-with-other-
brand also appear but weaken the human deception, so we treat them as edge cases.)

## Industry threat reports (how kits do it in delivery)

- **Custom web-font substitution** (Proofpoint 2019; The Register; BleepingComputer): the page source
  holds ciphertext, a WOFF font maps glyphs so the *browser* renders the real brand text. Scanners see
  gibberish, users see the brand. Visually at the screenshot level this is identical to a **font
  change**, which is what we test.
- **Logos as HTML/CSS tables or SVG, not image files** (Microsoft 2021; Proofpoint): the logo is drawn
  from markup / vector, so there is no logo *image* to extract or hash. This targets the logo
  *detector* (Faster-RCNN) rather than the *matcher*; our `text_as_logo` and wordmark-rendering probe
  the same surface (does the detector still find/box a logo).
- **Newer-version or split logos** (Push Security): kits swap in an updated brand logo or split it
  across sub-elements so image matching fails while humans still see the brand -> our **same-brand
  variant** attack.
- **Homoglyph / IDN** (Unicode UTS#39 confusables; ShamFinder 2019): replace letters with
  visually-identical characters from other scripts (Latin a U+0061 vs Cyrillic a U+0430). Used in
  domains, display names, and rendered brand text -> our **homoglyph wordmark** attack.
- **Color-specification variance** (Microsoft): the same logo rendered with different colour encodings
  to add variance -> our within-palette **recolor**.

## v2 realistic manipulation set (what we build and test)

Text-wordmark attacks (preserve spelling+colour+spacing; invisible to users):
1. `font_*` - realistic font pool (~16 Windows wordmark fonts, no novelty fonts), LogoMorph-style.
2. `case_*` - upper / lower / title.
3. `bold`, `italic` - weight/style.
4. `letterspacing` - tracking change.
5. `homoglyph` - confusable Unicode substitution, rendered.
6. `recolor_palette` - brand-plausible colour change (kept legible).
7. Combos: `font+case`, `font+spacing`, `homoglyph+font`.

Image/general attacks (preserve brand recognizability):
8. `samebrand_variant` - a different *official* logo of the same brand (from its 28-35 reference logos).
9. `trustbadge` - add a padlock / "Secure" badge near the logo (a real trust cue, not a competitor).
10. `logo_addtext` - small tagline beside the logo.

Controls kept from v1 for comparison: `original`, mild incidental transforms (`jpeg_90`, `scale_1p1`,
`rotate_1`) which a normal site might exhibit. The aggressive degradations stay in the v1 data as the
"detector-only, unrealistic" contrast but are not part of the realistic headline.

## Sources
- Hao et al., USENIX Sec 2024 (LogoMorph): https://www.usenix.org/system/files/usenixsecurity24-hao-qingying.pdf
- Ji et al., USENIX Sec 2025: https://arxiv.org/pdf/2405.19598
- Apruzzese et al., ESORICS 2023 (adversarial logo perturbations): https://www.giovanniapruzzese.com/files/papers/esorics23/esorics23.pdf
- Proofpoint, fake-font phishing: https://www.proofpoint.com/us/threat-insight/post/phishing-template-uses-fake-fonts-decode-content-and-evade-detection
- Microsoft, email techniques hiding in plain sight: https://www.microsoft.com/en-us/security/blog/2021/08/18/trend-spotting-email-techniques-how-modern-phishing-emails-hide-in-plain-sight/
- Push Security, AitM kit evasion: https://pushsecurity.com/blog/how-aitm-phishing-kits-evade-detection-p2
- Unicode UTS#39 confusables; ShamFinder (IDN homographs): https://arxiv.org/pdf/1909.07539
