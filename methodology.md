# Methodology

1. **Scope** - five states x three perspectives (cultural, business, harvesting) = 15 assessments.
2. **Dated evidence** - every observation lives in `data/evidence_registry.json` with a period
   (historical / current / upcoming), a signal and a verified flag. Only *current* records drive a
   classification; historical records are context and upcoming records are expectations.
3. **Signal assessment** - observations are kept separate from interpretation.
4. **Classification** - Positive, Negative, Neutral, Mixed or Insufficient Data. No current
   evidence means Insufficient Data, never a guess.
5. **Conditional outlook** - always "if conditions persist, plan for ..."; never a sales forecast.
6. **Preparation** - opportunities, risks and operational steps per assessment.
7. **Validation** - `check_state_report`, `check_websites` and `check_summary` in
   `pulse/analysis.py` verify state, perspective coverage, reference ids and scope, https website
   URLs and summary-versus-state consistency. A manifest with SHA-256 checksums detects later edits.
8. **South India consolidation** - built only from the validated state reports (offline: rules;
   live: Gemini, then checked against the same states).

## Business regions and websites
Regions and websites are curated reference data, not model output. In live mode the model returns
assessments only; regions and websites are attached afterwards, so it cannot invent URLs.

## Research step (`--research`)
Gemini with Google Search grounding proposes candidate records. A candidate is kept only if its
publisher matches a source in the grounding metadata; its URL comes from that metadata; it is
saved as `verified: false`. A human reviews it before it enters the registry.

A verified bundle proves internal consistency, **not** that the underlying facts are true.
