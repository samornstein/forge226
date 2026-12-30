# Forge226 0.15.2 upgrade

The 0.15 series adds the read-only workout-design comparison receipt and diverse page-discovery tool. Version 0.15.1 included partial plan outlines; 0.15.2 checks modality-specific original-plan discovery and same-dose alternatives or specific gaps. Exact catalog/search filters are unchanged. No athlete database schema or saved-plan model change is required. Use the existing preflight and marketplace rollback procedure. The prior 0.14 series compatibility notes below remain relevant.

One release includes coaching context and decision history, eight-week sport and recovery reviews, selected FIT work laps, travel and workout checks, local tracker updates and a collaborative race-to-session review. See skills/forge226-coach/references/integrated-review.md. The hosted dashboard and Garmin transport remain unchanged.

## Mac compatibility before installation

Use Python 3.10+ in the extracted forge226 directory. Verify the active data location with the installed plugin first. Keep the prior plugin and database. Pause concurrent edits.

    python3 -B bin/preflight.py "/absolute/path/to/athletes.sqlite3"

This reads one athlete database via SQLite read-only backup into a temporary directory. It checks database integrity, loads each version, validates the active plan, runs the report and compares plan rows and active pointers before cleanup. Compare the counts and active version with the installed plugin. Stop on discrepancies or errors. Review warnings separately. This checks compatibility only. External files, connections, live coaching quality and actual plugin registration require additional checks.

## Integration and release

Connected host tools supply shared context when available. Verify primary sources and dates in a fresh chat. Report inaccessible evidence. No automatic remote Drive API sync. Optional local mirrored-folder refresh is described in KNOWLEDGE-LIBRARY.md. An optional private coaching-sources.json beside the database can cache pointers keyed by athlete ID, for example

    {"example":[{"title":"Research index","topic":"run","url":"https://docs.google.com/document/d/example/edit","verifiedOn":"2026-01-01"}]}

Keep this file private and outside the package. Refresh stale entries manually after verifying the source.

After separate deployment approval, verify a fresh backup by restoring into a new directory. Retain the previous plugin and use the installed marketplace's supported update procedure. Avoid overwriting an existing installation with the fresh installer. Confirm version and tool discovery in a new session, check source retrieval and the local tracker, and repeat the version and data checks before coaching. If checks fail, stop writes and switch back to the retained plugin. Inspect a restored copy before any separately authorized data recovery. Never overwrite the live store.

Plan activation requires explicit user approval of the exact version. The `approved_version` field records the caller's assertion and cannot authenticate consent. Update any external `forge226_activate_plan` caller to pass the version explicitly approved by the athlete as `approved_version`, the draft being activated as `version`, and the last observed active version as `expected_active` (or `null` if no plan is active). Calls that omit `approved_version` or pass a value different from `version` fail before activation.
