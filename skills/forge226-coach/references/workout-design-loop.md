# Workout design loop — source to prescription to observed outcome

Use this loop for material changes to a key workout or a related series (swim, bike, run,
strength and triathlon). Routine questions and small time/schedule substitutions can stay
narrow. Never use a bigger workout merely because it is more ambitious; maintaining a
good workout is a valid decision. A citation is not implementation.

## 1. Diagnose and establish the comparison baseline

- Load the athlete and current saved version or explicitly identified draft. Inspect the
  exact current workout, its prior/next exposures, the training phase, race limiter and
  measurable adaptation. Reconcile latest actuals, dated intensity anchors, availability,
  equipment, travel, recovery, surrounding sessions including other sports and weekly
  ceilings. Distinguish observed history from goals, assumptions and provisional dates.
- For a series, trace every dated exposure and cumulative required and optional dose.
  Identify how a later session depends on the earlier one. Do not treat a current draft
  as active or a historical decision as approval for a new revision.

## 2. Discover plausible workout families and original methodologies

- Search by the desired stimulus AND by possible structures, not only the familiar
  author, template name or exact current workout. Examples: sustained repetition,
  broken/short-recovery threshold, continuous tempo, descending/progressive steps,
  variable-speed recovery, race-pace work within endurance, short/long aerobic power
  intervals, technique plus controlled repeats. Choose terms relevant to the actual sport.
- Use `forge226_knowledge_candidates` with discipline-specific and multisport plans,
  original athlete collections, relevant research and alternative structure/synonym
  searches. The tool refreshes the configured mirrored folder once and returns diversified
  page leads grouped by query family. Candidate discovery using plan/training_plan
  also includes training_plan_outline; original kind/status are preserved. Search
  workout_collection and coaching_manual separately (and other relevant genres) to
  include personal workout examples and original coaching methodology. Inspect
  partial outlines only for the exact workouts/pages and dose that are present;
  do not infer missing full-program weeks. A hit, title, or result count is not a workout
  verification. If unavailable, use authorized host connectors and live folder/catalog
  discovery, following source-library.md. Do not claim to have searched every source.
- For **each target workout modality**, explicitly name it (e.g., controlled cycling
  sweet spot, sustained swim aerobic repeats, run threshold, race-specific endurance).
  Search actual external original plan sources for that modality, through plan and
  outline genres across the relevant discipline and triathlon plans, using multiple
  synonymous structural/task queries, not just the discipline label or personal
  workout collection. Inspect distinct original prescriptions from independent
  plans/authors where available, including the week/day and adjacent progression.
  Record search attempts, inspected plan IDs and why each is useful or rejected;
  distinguish wholly different plans from duplicate editions/aliases. Personal
  workout collections and scientific studies supplement but do not replace this
  original-plan discovery. If fewer credible originals exist or access is blocked,
  state actual searches/no-match/access gaps and reason to proceed. Never invent
  sources, prescribe an adjacent modality as though the exact stimulus matched,
  or force a finding from every query.
- Prefer two or more credible independent families when available, including alternatives
  that could displace the baseline. Record coverage, important rejected families and
  specific missing or restricted sources. Breadth is not a quota: stop when the best
  plausible options and decision-changing uncertainties are covered. Under a genuine
  access gap, signal provisionality, rather than inventing search results.
- Open exact originals, with stable source ID, author/year/title, original URL/DOI,
  Drive link where known, physical PDF page and printed page if different, week/day,
  nearby progression and notes when available. Extract a concise, non-verbatim original
  prescription: work/repetition structure, intensity, intervening recovery, volume,
  time, terrain/equipment and program context. Check table layout visually when needed.
  A partial plan supports only the available excerpt, not a whole-program generalization.
  Do not confuse a source's half-marathon/5K pace with the athlete's measured threshold.
- Inspect original scientific findings that could change the choice (population, protocol,
  endpoint, comparisons, results, limitations and discussion). Compare conflicting
  findings when relevant. Identify the physiological or technical principle they support
  and the limit of transferring it to this athlete. Label abstract-only and uninspected
  access accordingly. No study proves a particular individualized session by analogy.

## 3. Construct and compare actual alternatives

Use all credible pathways as relevant: **KEEP** existing workout, **ADOPT** the
original structure directly when context fits, **ADAPT** it (state what changes and why),
or **REPLACE** it with another family or individualized design. Do not force every mode
or force a modification. Show a meaningful comparison with keep and at least the strongest
alternative; the gap may itself justify keeping. Before considering a larger dose, show
an actual alternative that preserves the **baseline modality and prescribed dose** while
changing a meaningful design lever (rep length/number, ordering, recovery, cadence or
other structure), where credible. Compare accumulated main-set work time or explicit
same-unit work distance for interval-based sessions, not merely total session length;
for endurance without a marked work set compare total duration or complete same-unit
distance. Explain how intensity anchors and estimated timings compare, and which lever
changes. If relevant inspected originals exist, adapt one or more to that matched dose
rather than only using the source's much larger volume as a foil. Do not call equal
minutes or distance an equal physiological load. Report a specific reason if no
credible same-dose alternative fits (for example, an unchanged protocol benchmark);
a poorly supported substitution or unsafe fit is not mandatory. The matched option
may be rejected in favor of keep or a justified different dose. For a series, compare complete sequences,
not six isolated winners. Explicitly reject options that make the next key session,
recovery week or race objective worse.

Normalize the source prescription and each candidate using common units and explicit
estimated times for distance reps. Compare intensity anchor (dated measurement, effort cue
or provisional estimate), accumulated prescribed quality time/distance, number and maximum
length of repetitions, between-rep recovery duration/type, work/(work+recovery) density,
total session minutes/distance, surrounding demand and intended progression. Time in
prescribed intervals is not measured time in a physiological zone. Equal quality volume
or density does not imply equal stimulus, safety, mechanical load or fatigue. Do not
silently convert swimming yards to meters, add a final recovery, or use a race goal as
an established zone. A workout may manipulate duration, intensity, quality time, density,
terrain, cadence/technique, repetition order, or preceding fatigue; say which lever
changes, which remains fixed, and the point in the program.

For each viable option, link the source locator to the exact element used or altered,
map primary research to the underlying adaptation (not proof of exact dose), compare
athlete history and current readiness, and state the trade-off, why it fits or fails
this date/phase, and cross-sport recovery cost. State what would change the verdict.
Distinguish published findings, coaching methodology, extrapolation, coaching judgment,
measured athlete outcomes and calculations. Avoid choosing by source prestige.

## 4. Select, prescribe and check

Present the full executable proposed workout (warm-up, structured repetitions, intensity
anchors/cues, intervening recovery and cooldown, total, terrain/equipment as needed),
not a source list or the name of a workout. Include baseline versus proposed, original
versus adapted prescription, why preferred over strongest rejected option, conditions,
fallback and success cue. Resolve time arithmetic and swim distance. Explain optional
progression gates and dependencies, then check adjacent sessions and series totals.
Preserve approved decisions outside scope. Do not turn a chosen option into a saved or
activated plan without required authorization.

Call `forge226_workout_design_review` for each materially changed key session or for a
representative session plus separately documented full-series alternatives when the task
covers many sessions. For a user-requested rigorous six-week workout audit, run it on
all materially reviewed sessions for which prescriptions are available; report coverage.
This contract checks a caller-supplied comparison and arithmetic, not citation truth,
physiological suitability or safety. When absent, manually recompute and disclose.
A pass is not user approval. For a full candidate plan, also run `review_candidate`,
`review_progressions`, and appropriate weekly/availability checks as applicable. Keep
the existing version/approval/publish gate unchanged.

## 5. Observe and feed back

Define the next checkpoint using measurable comparable execution (laps/reps, actual
pace/power, HR, cadence, stroke quality, RPE, durability, fueling, subjective fatigue and
subsequent training as applicable). Record baseline or unknown, success bounds,
comparable conditions, stop/reduce/repeat/substitute/progress triggers and when to review.
Plan and observed execution are separate. No wearable-only inference. Consider the
effect on surrounding sessions and verify successful adaptation over time. Use existing
comparison/weekly review and lap tools, not total average as proof of intensity. Confirm
learning with the athlete before recording a minimal decision via `record_decision`
and use `supersedes` for the outcome; use the existing decision history in future reviews.
Never treat a proposal or synthetic test as observed evidence or activate it. Do not
add new background jobs or auto-write preferences.

## Tool contract

**forge226_knowledge_candidates** input
```json
{"request":{"families":[
  {"family":"continuous work","queries":[{"query":"tempo","discipline":"run","kind":"plan"},{"query":"threshold","discipline":"triathlon","kind":"plan"}]},
  {"family":"broken work","queries":[{"query":"interval","discipline":"run","kind":"plan"},{"query":"recovery","discipline":"run","kind":"research"}]}
],"limitPerFamily":6}}
```
Provide one to eight families, one to four literal queries each (max 20 overall), optional
discipline/kind/week per query. Plan-family aliases in this candidate tool include
training_plan and training_plan_outline; query receipts list includedKinds. Exact
knowledge_catalog and knowledge_search retain exact kind semantics. Explicitly query
workout_collection, coaching_manual, research and other relevant genres as appropriate.
Leads are diverse by document, with exact query/page counts and truncation; not semantic
matches or exhaustive evidence. Retain original genre/access status and the exact
available content, particularly when considering partial outlines. Open candidate pages and
repeat alternative synonyms or host searches if the result is narrow.

**forge226_workout_design_review** input `{"review": {...}}`. This is a private, non-saving
receipt, separate from the saved plan schema. Supply:

- `targetModality` names the actual stimulus/format for this review, not only sport.
- `sport` (Run/Bike/Swim/Strength/Other), `baselineVersion` (positive integer or
  new/unsaved/unknown), text `scope, phase, limiter, raceDemand, adaptation,
  athleteEvidence, surrounding, constraints, progression`.
- `sourceSearches`: array of `{family,query,disposition,limitations}` for actual
  searches. Prefer two independent families; `searchGap` explains genuine limitations.
- `planSearches`: actual modality-targeted original plan searches, as
  `[{family,query,disposition,limitations,sourceIds:[...]}]`. Source IDs here must
  identify read original plan/outline records in sources, not a personal collection
  or an unavailable title. Record no-match and rejected-family attempts with reasons
  and empty IDs where appropriate. At least two independently identified original
  plans when available; `planSearchGap` explains any specific limitation. The
  tool checks receipt identities/links, cited original-plan search lineage, and flags shared authors; it cannot prove
  search completeness, true independence or correct application. Do not count
  duplicate editions or renamed sources.
- `sources`: array of `{id,title,author,year,kind,access,url,locator,readDepth,summary,
  limitations}` with optional one-based `physicalPage`. Year is text (unknown with
  reasons if unavailable). Kind = plan/research/method/collection/athlete. Access =
  full/partial/abstract/indexed/restricted/unavailable. Plan sources add
  `originalPrescription,neighboringProgression`; research adds
  `population,finding,transferLimit`. Report both physical page and actual week/day or
  section in locator, and both original/Drive links in prose where available.
- `options`: two to twelve entries, exactly one mode=keep, at least one other
  adopt/adapt/replace. Each supplies text
  `id,mode,application,adaptation,why,tradeoff,phaseFit,adjacentFit,timeBasis`,
  arrays `sourceIds,scienceIds` of the IDs actually read and cited, and changed options
  `scienceBridge,transferLimit`. Link adopt/adapt to a read original. A research access
  gap is `researchGap`, not a false citation. `timeBasis` is exact or estimated,
  and estimated requires `estimateBasis` (e.g., illustrative distance-to-time pace,
  planned swim send-off). Include `minutes` and `workout:{sport,steps:[...]}`;
  each step follows plan_workflow's label/time in minutes, optional distance/unit,
  optional nested repeats, plus explicit `role` of warmup/work/recovery/easy/cooldown/
  technique/other. Work steps require a target string. Role work is prescribed main-set
  time, not necessarily a threshold interval or measured zone. Benchmarks may use
  work role with a benchmark-specific target. Use fractional minutes for seconds.
  For optional extension, compare the complete extended option separately.
- `doseMatch:{alternativeId,metric,unit?,whyComparable,structureChange}` identifies
  the full non-keep alternative at the baseline's relevant prescribed amount.
  Metric is workMinutes or workDistance when baseline has work steps; totalMinutes
  or totalDistance for endurance without a marked work set. Distance requires
  complete explicit same-unit applicable step distances; use time comparison
  (estimated with basis if appropriate) if rest/distance coverage is incomplete.
  Compare actual different structure/targets, with original-plan source attribution
  when relevant inspected plans are available; merely renaming a workout fails. If inspected candidates are genuinely not transferable, document the specific planSearchGap rather than pretending the alternate derives from them.
  `doseMatchGap` explicitly explains a genuine inability to construct a credible
  comparison without forcing a workout. The tool reports arithmetic and whether
  main-set target labels differ, not equality of physiological stimulus.
- `selectedId,whyPreferred,whyNotStrongest,conditions,fallback` as text.
- `feedback:{reviewWhen,adjustIf,nextAction,metrics:[{metric,baseline,successCriterion,
  comparableConditions}]}`.

Example arithmetic only (synthetic, not an athlete prescription): four 6-minute work
steps with three 2-minute jogs gives 24 minutes work, 6 minutes recovery,
80% work/(work+recovery) density; two 12-minute work steps with one 3-minute jog
gives 24 minutes work, 3 minutes recovery, 88.9% density and double the uninterrupted
rep duration. Different structures require independent coaching assessment.
The tool returns arithmetic for each option and selected-vs-keep delta. It does not
retrieve or verify the cited source, judge effectiveness or authorize changes.

