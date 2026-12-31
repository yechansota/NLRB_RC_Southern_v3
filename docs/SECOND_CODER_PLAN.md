# Second human coder: sample, instructions and agreement plan (v3, DRAFT)

Status: draft, 2026-12-09, changed 2026-12-29 (A19, A20) and 2026-12-30 (A23). Not frozen. Decided by the author on 2026-12-09: RM
minimum of 20 (§1) and the rule κ < 0.6 for `manufacturing` (§6). Decided on 2026-12-29: pairs, seeds, two sessions, and the limits
of 90% and 10% (§1, §4 to §6). Decided on 2026-12-30: how the cases are drawn, what the coders use and enter, and which κ counts
(§1, §2, §4 to §6). No point is open.
Related: `docs/PROTOCOL.md` §3 (campaign construction) and §10 (agreement rule); v2.3 `docs/CODING_MANUAL.md` §1–4
(coding rules, reused) and §8 (v2.3 second-coder design, frozen, not modified).

## 0. Difference from v2.3

The frozen v2.3 design (`CODING_MANUAL.md` §8, `src/second_coder.py`) stratifies by keyword signal
(signal / no signal, equal allocation, seed 20261125) and codes the industry group only. v3 stratifies by case type
(RC / RM) and adds the variables v3 needs (§2). `src/pair_check.py` draws the pairs of petitions and computes the shares of §6
(A19). `src/case_check.py` makes the sheet in which the author codes, draws the cases and computes their agreement (A23). The v2.3
files are not edited.

## 1. Sample

- **Frame.** RC and RM cases filed 2013–2025 in the five states after the exclusion list (`10-RC-305694`):
  943 cases (v2.3 access log entry 4). RD cases are not sampled; they enter campaign construction only. Each session has a frame of
  its own (§5), and the rules below hold for each of them (A23).
- **Strata.** `case_type` ∈ {RC, RM}.
  - RC: proportional 10%, `n_RC = ceil(0.10 · N_RC)`.
  - RM: `n_RM = min(N_RM, max(ceil(0.10 · N_RM), 20))`. A plain 10% of RM would be too few cases to estimate
    agreement (RM share of RC+RM was 1.8% before Cemex and 7.1% after; v2.3 access log entry 6).
  - Weight for the random part: `w_s = N_s / n_s`.
  - v2.3 counted 915 RC and 28 RM cases, so the random part of both sessions together has at most 121 cases. One draw for all years
    would have had 112.
- **Boundary census (all, unweighted).** Every case whose industry the author marked as unclear with `decision:` in `naics_notes`
  (A23; `CODING_MANUAL_V3.md` §1). A case that was drawn at random as well is coded once and counts in both parts. Cases at the edge
  of a campaign rule are no longer added. The pairs cover them (A19), and a list of them would show which pairs the rules joined.
- **Seed.** 20261230, for the sample of cases, the draw of the pairs and their order (A19). It is written into
  `docs/DATA_ACCESS_LOG_v3.md` before the draw.
- **Once only.** The sample file is never redrawn. Access log entry: Level = case list; Outcome = none;
  Predictors = none.
- **After the author** (A23). The cases of a session are drawn when the author has coded all its petitions, about 760 in session 1.
  The author's codes are stored with the draw, and these are the codes that are compared.
- **Seal.** The draw and the workbook use case-record fields only. No closing reason, tally, certification or
  withdrawal field is included. The workbook shows the unit that the petition asks for, not the voting unit, because the database has
  a voting unit only if votes were counted (A23).
- **Pairs** (A19). The coder judges two kinds of pairs, mixed in random order (seed 20261230).
  - *Joined pairs*: all pairs that a campaign rule joined (list of `src/campaigns.py`). These are the links that hold a group
    together; in a chain of three petitions the first and the third are not a pair of their own.
  - *Other pairs*: at most 100 pairs of petitions by one national union that are not in one campaign, drawn from five strata. A
    pair belongs to the first stratum that fits. Only neighbors in filing order are listed; otherwise one chain with many sites
    would fill a stratum. N_h, the number of pairs in a stratum, is written down before the draw. A stratum with fewer pairs than
    planned is used in full. Each pair has the weight N_h / n_h.

| Stratum | Pairs | n_h |
|---|---|---|
| 1 | nearly equal employer names (definition of A17), same county, at most 365 days apart | 30 |
| 2 | employer names not nearly equal, same facility address or ZIP code, at most 365 days apart | 20 |
| 3 | joined by rule 1 or 2, but kept apart by the 365-day end of a campaign (A17) | 20 |
| 4 | same employer and county, 366 to 545 days apart | 15 |
| 5 | same employer and state, at most 365 days apart; the counties differ or one is missing | 15 |

A pair joined by rule 3 or 4 can also belong to a stratum, because these rules join different campaigns. It is shown once and
counts in both places. Pairs that the rules miss outside the five strata stay unknown (PROTOCOL §12).

## 2. Variables the second coder codes

| Variable | Rule source | Notes |
|---|---|---|
| `naics`, a NAICS code of two to six digits | `CODING_MANUAL_V3.md` §1 (draft), v2.3 manual §1–2 | The script derives two codes from it (A23): `manufacturing` (NAICS 31–33 = 1), the v3 subgroup (`scope.subgroup` in prereg.yaml), and `industry_group` (7 target groups, `non-target`, Unclassified) for comparability with v2.3. Petitions of 2024–2025 in session 2 (A20) |
| `naics_confidence` | v2.3 manual §1 | High/Medium vs other is reported |
| `county_fips`, `county_confidence` | v2.3 manual §4 | Check of the A11 script and input to a sensitivity analysis only; the primary county comes from the script. Cases of 2024–2025 in session 2 only (§5) |
| `same_campaign`, `same_cluster` (pairs only) | `CODING_MANUAL_V3.md` §4 (draft) | yes, no or cannot tell; both questions for every pair (A19) |

Stage 2 outcomes are not coded by the second coder: they follow mechanically from case status and are sealed.

## 3. Eligibility

- Exclude anyone who has seen, for any case in the frame: the author's codes, the assisted suggestions (workbook columns AD–AJ),
  `assist_sealed.b64` or its decoded content, the review helper workbooks, or any
  machine-generated output (text, suggestions or codes) about these cases (including the project's working
  discussions).
- Exclude the first coder.
- No employment or business tie to the author's employer, its affiliates, or the sampled employers.
- Signs a short self-declaration of prior exposure before receiving the workbook; the declaration is kept with the
  access log (name not published without consent).

## 4. Instructions for the second coder

1. The author sends you the rules in a file: v2.3 `CODING_MANUAL.md` §1–4, and §1 and §4 of the v3 coding manual. Do not open the
   repository of v2.3 before all cases are coded, those of session 2 included: it holds the author's codes and machine-generated
   suggestions for these petitions (A23). You do not get the campaign rules (v3 manual
   §3, PROTOCOL §3, v2.3 manual §5) or §1 of this plan. Do not look them up, and do not open the scripts, before all pairs are
   answered, those of session 2 included. Do not read the README results, the portfolio brief, the feasibility report or any v2.3
   output.
2. The pairs come first. You get the cases when the pairs are returned, because the search for an industry can bring up news about a
   campaign (A23).
3. Answer the pairs in `pairs_1.csv` (session 2: `pairs_2.csv`), and use nothing but the names, places and dates in it. Code the
   cases only in `cases_1.xlsx` (session 2: `cases_2.xlsx`). Do not open `naics_review_*.xlsx`, the first coder's notes, or any file
   in `outputs/`.
4. For the cases, not for the pairs, use the columns of the sheet and public documents (company and government pages, permits, NAICS
   definitions). Write each source in `naics_source`. Do not open case pages of nlrb.gov or news about a campaign (A23).
5. If you see the outcome of a case by chance (election result, certification, withdrawal, dismissal), do not write it in any cell
   or note, and do not discuss it with the author.
6. A row counts as coded only with a tier and your initials and date. Code row by row; do not fill initials in bulk.
7. Do not discuss cases or pairs with the first coder until agreement has been computed.
8. Tiers and boundary decisions rest on the evidence for the case only.

## 5. Two sessions

Two sessions (A19; replaces the decision of 2026-12-09 on cases of 2024–2025).

| Session | When | Cases | Pairs |
|---|---|---|---|
| 1 | before registration | sampled cases filed 2013–2023 | both petitions filed 2013–2023 |
| 2 | after registration and unsealing of the places, before the holdout is scored | sampled cases filed 2024–2025 | at least one petition filed in 2024 or later |

The cases are drawn for each session on their own, like the pairs (A23; was: once for all years). Petitions of 2024–2025 get their
missing states (A21) and the author's codes (A20) only after registration, so they cannot be drawn before. The other pairs of
session 2 are drawn in the same way, again at most 100, with their own N_h. The first workbook therefore holds no sealed place.
Session 2 also holds the joined pairs with a petition of 2026 that completes a campaign (A16).

The author codes `manufacturing` in the same two rounds (A20), petitions of 2024–2025 before session 2. Its agreement for
2024–2025 is therefore computed and reported after registration.

Agreement is never broken down by county or by single year.

## 6. Agreement report

- **Measures for cases.** Percent agreement and Cohen's κ for each code of a case in §2. For binary measures (target vs not,
  manufacturing vs not, High/Medium vs other) also PABAK (Byrt, Bishop & Carlin 1993) and Gwet's AC1
  (Gwet 2008), because a low-prevalence category can give high agreement with low κ (Feinstein & Cicchetti 1990). For the county,
  the code of the script is compared with that of the second coder.
- **Parts.** RC stratum, RM stratum, random sample weighted by `N_s / n_s`, boundary census unweighted.
- **Intervals for cases.** 95% stratified bootstrap (resample within session and case type), 999 draws, seed 20261231 (A19).
- **Shares for pairs** (A19). Joined pairs: share of yes for `same_campaign` (rules 1 and 2) and for `same_cluster` (rules 3 and
  4). Other pairs: weighted share of yes for `same_campaign`, that is Σ (N_h / n_h) · yes divided by Σ (N_h / n_h) · (yes + no);
  the share of each stratum is shown next to it. Only yes and no enter a share. The number of `cannot tell` is reported apart.
- **Intervals for shares.** 95%, exact (Clopper & Pearson 1934). For the weighted share they use the effective number of pairs of
  Korn and Graubard ([1998](https://www150.statcan.gc.ca/n1/en/catalogue/12-001-X19980024356)), at most the number of answers. If
  the answers do not differ within any stratum, that number cannot be computed, and (Σ weights)² / Σ weights² takes its place.
  Pairs of one employer are not independent, so the intervals can be too narrow.
- **κ for pairs** compares the rules with the coder over all pairs, without weights, and is given for reference only. If it cannot
  be computed, the report says "not estimable", which does not count as a pass.
- **Action rule for `manufacturing`** (decided 2026-12-09). If binary κ is below 0.6, the README states it as the main measurement
  limitation and adds a sensitivity analysis without disagreed cases. The 0.6 cut-off is a choice, not a literature-based
  standard. The κ that counts is the weighted one of the random sample, for `manufacturing` against everything else: 0, tier Low and
  unknown (A23). The value itself is compared with 0.6, not the end of its interval. κ of the RC stratum, the RM stratum and the
  boundary census are shown, but decide nothing, because RM cases are few and boundary cases are hard by selection. If κ cannot be
  computed, this counts as below 0.6.
- **Action rules for pairs** (A19; replace κ < 0.6 for `same_campaign`).
  - Less than 90% yes among the joined pairs, for either question: the README names this as a main measurement limitation, and the
    analyses are repeated without the links that got a no: "no" to `same_campaign` cuts links of rules 1 and 2, "no" to `same_cluster`
    those of rules 3 and 4 (A28, `src/without_links.py`). The primary analysis keeps the campaigns of the rules.
  - More than 10% yes (weighted) among the other pairs: the analysis with nearly equal names (A17) is reported next to the primary
    one. If most of these yes answers, by weight, come from strata 3 and 4, the analysis with doubled day limits (PROTOCOL §11) is
    reported there as well, because similar names do not concern those pairs.
  - The share itself is compared with the limit, not the end of its interval. 90% and 10% are the author's choice; they do not come
    from the literature.
- **Timing.** Agreement is computed once per session, before the coders discuss. Each session is reported on its own, after the
  second one also both together. An action rule applies if any of these numbers calls for it. The analyses without rejected links
  wait for session 2, so that training and holdout years are treated in the same way.
- **After the discussion.** The first coder resolves disagreements, writes the reason in `naics_notes`, and the number of changed
  codes is reported. Changes go to the deviation log before the panel is rebuilt (PROTOCOL §10).
- **No second coder before registration:** reported as the main measurement limitation, not a stop rule
  (PROTOCOL §10).
- **Output.** `outputs/coding/second_coder_v3_agreement.csv` (summary) and `..._cases.csv` (case rows; those of 2024–2025 after
  session 2 only). A case row holds session, case type, N, n, the boundary mark, codes and tiers of both coders, and whether the
  counties agree. It has no case number, name or place (A23). The rows are sorted by what they hold, because the order of the draw can
  be worked out from the public seed. κ of the industry codes can be computed again from these rows. The shares for pairs are in the
  output of `src/pair_check.py`, which prints totals only.

## 7. Limits

- Pairs that the rules miss outside the five strata stay unknown.
- Pairs of one employer are not independent of each other, so the intervals can be narrower than they should be.
- The repositories are public. This one holds all campaign rules, and §5 of the v2.3 manual holds rule 1. The second coder gets no
  rules and is told not to look them up (§4), but whether this is kept cannot be verified.
- The public repository of v2.3 holds the coding workbook with the author's industry codes, and the machine-generated suggestions.
  The second coder is told not to open it (§4), but this cannot be verified either (A23).
- The search for an industry in session 1 can bring up news about a campaign, so session 2 can be less blind than session 1.
- κ rests on few cases: about 90 random ones in session 1 and about 30 in session 2. A value near 0.6 can fall on either side of the
  limit by chance, above all in session 2, and one of the three numbers below it is enough for the rule to apply (§6).
- The seed is public. The script draws only after the author's sheet is finished, but the author could work out the sample earlier.

## References

- Byrt, T., Bishop, J., & Carlin, J. B. (1993). Bias, prevalence and kappa. *Journal of Clinical Epidemiology*,
  46(5), 423–429.
- Clopper, C. J., & Pearson, E. S. (1934). The use of confidence or fiducial limits illustrated in the case of the binomial.
  *Biometrika*, 26(4), 404–413. https://doi.org/10.1093/biomet/26.4.404
- Feinstein, A. R., & Cicchetti, D. V. (1990). High agreement but low kappa: I. The problems of two paradoxes.
  *Journal of Clinical Epidemiology*, 43(6), 543–549.
- Gwet, K. L. (2008). Computing inter-rater reliability and its variance in the presence of high agreement.
  *British Journal of Mathematical and Statistical Psychology*, 61(1), 29–48. https://doi.org/10.1348/000711006X126600
- Korn, E. L., & Graubard, B. I. (1998). Confidence intervals for proportions with small expected number of positive counts
  estimated from survey data. *Survey Methodology*, 24(2), 193–201. https://www150.statcan.gc.ca/n1/en/catalogue/12-001-X19980024356
