## 0.15.2

- Substantial key-workout reviews must identify target modality, document actual external original-plan discovery across relevant independent originals or a specific gap, and compare a meaningful actual dose-matched alternative, not solely a higher-volume source session. Original-plan provenance and computed dose-match receipts are structural checks, not evidence or physiological validity.

## 0.15.1

- Candidate plan-family discovery (plan/training_plan) now includes partial training_plan_outline sources, with original kind, access status and page metadata preserved. Exact catalog and search kind semantics are unchanged.
- Documented explicit discovery of personal workout collections, coaching manuals and other genres; added real-PDF coverage test.

## 0.15.0

- Added a mandatory source-to-prescription design loop for material key-workout series, with explicit keep/adopt/adapt/replace comparison, original prescription and scientific transfer, complete structured dose, and observed outcome gates.
- Added read-only multi-family lexical discovery with document-diverse page leads and query coverage.
- Added a non-saving workout-design receipt and arithmetic comparison tool. Existing athlete data, plan approval, validation and publishing paths are unchanged.

## 0.14.1

- Normalize plan/training_plan kind aliases and granular discipline topics for actual catalog filtering, preserving original category labels.

## 0.14.0

- Add optional owner-private incremental PDF page index, catalog metadata, page citations, local search, and explicit host-connector freshness/fallback instructions. No athlete database schema change or Drive credential handling.

## 0.13.0 candidate

- Add integrated coaching review, decision history, workout checks and offline preflight. See UPGRADE.md.

## 0.12.2

- Check the final Garmin activity date before using weekly totals to prescribe the next week's running.
- Compare the last completed week with prior weeks and flag material proposed reductions for review.

## 0.12.1

- Export a validated, plan-only snapshot for owner-authorized updates to an existing hosted dashboard.
- Document how to publish plan changes through a connected dashboard while retaining the existing Site and audience.

## 0.12.0

- Added private Garmin training tracking, original FIT import, backup and portable export.
- Added weekly execution review, estimated load and the taper forecast, performance benchmarks, and race evidence.
- Added approval-based local plan revisions and saved lessons for future plans.

## 0.11.0

Planning briefs, race-block comparisons, linked progression, structured repeats and distance, plan-only hosting, schedule previews and version-checked move drafts.

## 0.10.0

Required and optional volume, structured workout profiles, Excel calendar export and three-profile coaching evaluation guidance.

## 0.9.3

Adapt source sets across swim, bike and run, verify workout arithmetic, and trace related sessions through peak and taper.

## 0.9.2

Compare recent readiness with relevant historical race builds and audit progression through peak and taper.

# 0.9.1

One shared swim, bike and run framework library with scalable main sets and phase guidance.

# 0.9.0

Resource-informed workout design, weekly run work by effort, and planned hours in the week heading.

# 0.8.0

## Coaching and reusable workflows
Review full history and typical weekday patterns before prescribing the season. Separate re-entry load, historically repeated volume and availability. Persist rest/active-recovery preferences. Use conditional repeated build weeks, realistic peaks, travel and recovery adjustments. Never treat one athlete’s schedule as a template for all athletes.

## Tools and presentation
Added forge226_history_summary and forge226_garmin_sync_all. Added generic month/week/day calendar, phase navigation, workout detail and consistent totals to the bundled dashboard. Existing schemaVersion 1 plans remain readable.

## Reliability
Use same-origin form referrer policy while retaining strict Host, Origin and CSRF validation. Use verified macOS system CA fallback only when Python has no default trust bundle; explicit certificate configuration remains authoritative. Explain TLS/network/form/key failures separately. Record lock owner metadata without automatically terminating processes. Disable canonical PTY line buffering while the same-chat runtime is active, restoring it on exit.

## Privacy and limits
No athlete profile, plan, history, wellness, tokens, personal hosting IDs or credentials are included. Providers still require each athlete’s authorization. No automatic cloud sync, new Garmin metrics, or public publishing is added. Tests use synthetic data; live provider availability and real-account behavior can vary.
