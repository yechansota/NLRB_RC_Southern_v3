# Second human coder: sample, instructions and agreement plan (v3, DRAFT)

Status: draft, 2026-12-09. Not frozen. Decided 2026-12-09 by the author: RM minimum of 20 (§1), scalar-only county agreement for 2024–2025 cases (§5), κ < 0.6 action rule (§6). Items marked **[OPEN]** need the author's decision before the sample is drawn.
Related: `docs/PROTOCOL.md` §3 (campaign construction) and §10 (agreement rule); v2.3 `docs/CODING_MANUAL.md` §1–6
(coding rules, reused) and §8 (v2.3 second-coder design, frozen, not modified).

## 0. Difference from v2.3

The frozen v2.3 design (`CODING_MANUAL.md` §8, `src/second_coder.py`) stratifies by keyword signal
(signal / no signal, equal allocation, seed 20261125) and codes the industry group only. v3 stratifies by case type
(RC / RM) and adds the variables v3 needs (§2). v3 gets its own script; the v2.3 files are not edited.

## 1. Sample

- **Frame.** RC and RM cases filed 2013–2025 in the five states after the exclusion list (`10-RC-305694`):
  943 cases (v2.3 access log entry 4). RD cases are not sampled; they enter campaign construction only.
- **Strata.** `case_type` ∈ {RC, RM}.
  - RC: proportional 10%, `n_RC = ceil(0.10 · N_RC)`.
  - RM: `n_RM = min(N_RM, max(ceil(0.10 · N_RM), 20))`. A plain 10% of RM would be too few cases to estimate
    agreement (RM share of RC+RM was 1.8% before Cemex and 7.1% after; v2.3 access log entry 6).
  - Weight for the random part: `w_s = N_s / n_s`.
- **Boundary census (all, unweighted).** Every case that, when the sample is drawn, carries
  (a) a `decision:` flag in `assist_flags` or `naics_notes`; or
  (b) a campaign-rule boundary under PROTOCOL §3: same employer, county and national union
  within 365 days but not in one base episode (rule 2, A14, A17),
  multi-site brand within 90 days (rule 3), installation contractor cluster (rule 4), or a pair whose match depends
  on name normalization.
- **Seed.** Fixed and written into `docs/DATA_ACCESS_LOG_v3.md` before the draw. **[OPEN: seed value]**
- **Once only.** The sample file is never redrawn. Access log entry: Level = case list; Outcome = none;
  Predictors = none.
- **Seal.** The draw and the workbook use case-record fields only. No closing reason, tally, certification or
  withdrawal field is included.

## 2. Variables the second coder codes

| Variable | Rule source | Notes |
|---|---|---|
| `industry_group` (7 target groups, `non-target`, Unclassified) | v2.3 manual §1–2 | comparability with v2.3 |
| `manufacturing` (NAICS 31–33 = 1) | `CODING_MANUAL_V3.md` §1 (draft) | v3 subgroup (prereg `subgroups: manufacturing`) |
| `naics_confidence` | v2.3 manual §1 | High/Medium vs other is reported |
| `county_fips`, `county_confidence` | v2.3 manual §4 | Check of the A11 script and input to a sensitivity analysis only; the primary county comes from the script. 2024–2025 cases: scalar output only (§5) |
| `same_campaign` (boundary pairs only) | PROTOCOL §3, `CODING_MANUAL_V3.md` §3–4 (draft) | yes / no for each listed candidate pair |

Stage 2 outcomes are not coded by the second coder: they follow mechanically from case status and are sealed.

## 3. Eligibility

- Exclude anyone who has seen, for any case in the frame: the assisted suggestions (workbook columns AD–AJ),
  `assist_sealed.b64` or its decoded content, the review helper workbooks, or any
  machine-generated output (text, suggestions or codes) about these cases (including the project's working
  discussions).
- Exclude the first coder.
- No employment or business tie to the author's employer, its affiliates, or the sampled employers.
- Signs a short self-declaration of prior exposure before receiving the workbook; the declaration is kept with the
  access log (name not published without consent).

## 4. Instructions for the second coder

1. Read v2.3 `CODING_MANUAL.md` §1–6 and the v3 coding manual. Do not read the README results, the portfolio brief,
   the feasibility report or any v2.3 output.
2. Code only in `second_coder_v3.xlsx`. Do not open `naics_review_*.xlsx`, the first coder's notes, or any file in
   `outputs/`.
3. Use the evidence columns and public documents (company and government pages, permits, NAICS definitions, NLRB
   case pages). Write each source in `naics_source`.
4. NLRB case pages show case outcomes. Do not write any outcome (election result, certification, withdrawal,
   dismissal) in any cell or note, and do not discuss outcomes with the author.
5. A row counts as coded only with a tier and your initials and date. Code row by row; do not fill initials in bulk.
6. Do not discuss cases with the first coder until agreement has been computed.
7. Tiers and boundary decisions rest on the evidence for the case only.

## 5. Seal conflicts to resolve before the draw

- **County, 2024–2025 cases.** prereg.yaml sets `county_coding_2024_2025: script_only_sealed_output_scalar_share`.
  A case-level agreement file with counties for 2024–2025 cases would show the author part of the sealed county
  pattern. Decided: for 2024–2025 sampled cases, county agreement is written only as a scalar (agreement, κ), and the
  case-level county columns for those cases are withheld until unsealing.
- **Reporting.** Agreement is never broken down by county or by year.

## 6. Agreement report

- **Measures.** Percent agreement and Cohen's κ for each variable in §2. For binary measures (target vs not,
  manufacturing vs not, High/Medium vs other, same campaign) also PABAK (Byrt, Bishop & Carlin 1993) and Gwet's AC1
  (Gwet 2008), because a low-prevalence category can give high agreement with low κ (Feinstein & Cicchetti 1990).
- **Parts.** RC stratum, RM stratum, random sample weighted by `N_s / n_s`, boundary census unweighted.
- **Intervals.** 95% stratified bootstrap (resample within strata). **[OPEN: draws, seed]**
- **Timing.** Computed once, before the coders discuss. The first coder then resolves disagreements, writes the
  reason in `naics_notes`, and the number of changed codes is reported. Changes go to the deviation log before the
  panel is rebuilt (PROTOCOL §10).
- **Action rule (decided 2026-12-09).** If binary κ for `manufacturing` or for `same_campaign` is below 0.6, the README states
  it as the main measurement limitation and adds a sensitivity analysis without disagreed cases. The 0.6 cut-off is a
  choice, not a literature-based standard.
- **No second coder before registration:** reported as the main measurement limitation, not a stop rule
  (PROTOCOL §10).
- **Output.** `outputs/coding/second_coder_v3_agreement.csv` (summary) and `..._cases.csv` (case rows, subject to §5).

## References

- Byrt, T., Bishop, J., & Carlin, J. B. (1993). Bias, prevalence and kappa. *Journal of Clinical Epidemiology*,
  46(5), 423–429.
- Feinstein, A. R., & Cicchetti, D. V. (1990). High agreement but low kappa: I. The problems of two paradoxes.
  *Journal of Clinical Epidemiology*, 43(6), 543–549.
- Gwet, K. L. (2008). Computing inter-rater reliability and its variance in the presence of high agreement.
  *British Journal of Mathematical and Statistical Psychology*, 61(1), 29–48. https://doi.org/10.1348/000711006X126600
