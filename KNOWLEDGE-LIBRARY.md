# Private coaching source library (0.14)

The owner-authorized source library remains in Drive or another owner-controlled local mirror. Forge226 never downloads or uploads remote files, authorizes Drive access, or bundles user documents. No public directory, private Drive ID, account path, or downloaded source belongs in this repository.

## Local setup

Use the data directory reported by `forge226_status`. Put `knowledge-library.json` beside (not inside) the athlete database with the single key `root` identifying the absolute path of the **specific coaching library folder**, not the entire Drive or home directory. Alternatively set `FORGE226_KNOWLEDGE_ROOT` in the local runtime. Do not create/configure a root without owner approval. Install the optional parser only in the owner's private dependency directory:

    python3 -m pip install --target "/path/to/private/data/knowledge-pdf-dependencies" -r requirements-knowledge.txt

The local MCP server loads that dependency lazily. No dependency download occurs during coaching. The rest of Forge226 remains usable without a library or parser.

The cache `coaching-library-v2.sqlite3` is owner-private (mode 0600), separate from the athlete store and disposable. Every catalog/search/page request scans the configured folder tree for PDFs and incrementally extracts new or changed documents. Unavailable source files are retried, missing documents are removed from the cache, and duplicate byte content is flagged without modifying either original. A successful mirror scan does not mean every Drive file has synchronized; use the host to verify the live directory if its freshness matters. No background service or schedule is required. A source whose bytes are unsupported, encrypted, too large (>80 MiB or >800 pages), or textless must be verified using the host visual PDF tools. OCR is not performed by this runtime.

### Optional manifest

A CSV named `Forge226 Source Catalog.csv`, anywhere below the configured root, provides provenance. Use UTF-8, one row per document, and a relative path from the configured library root. Include:

    sourceId,title,author,year,kind,discipline,driveUrl,originalUrl,relativePath,status,verifiedOn,pageCount,programWeeks,notes,sha256

Kind examples: plan (alias for training_plan), research, resource. Specific topic labels such as Cycling / Durability are routed to the discipline while the original label is retained. Discipline examples: swim, bike, run, triathlon, strength, block, recovery, fuel, race, analytics. Use the original publisher's metadata, physical PDF page count, and SHA-256 of actual bytes if independently verified. Completeness labels are catalog claims; use the PDF itself to check each week and relevant page. A row without a file is not retrieval evidence. Newly discovered PDFs without rows remain searchable but marked Pending Verification; never promote their status based on a filename. Optional Drive and original URL links come from the owner-approved catalog, not from filenames. The local generated id is deterministic by relative path; use the canonical sourceId when cataloged. Moving a resource changes the local id but not its stable catalog sourceId.

## Retrieval workflow

Start with `forge226_coaching_context` when available to find current decision/source pointers, then `forge226_knowledge_status`. When configured and available:

1. Use `forge226_knowledge_catalog` (optional discipline, kind, offset/limit) to locate actual PDF entries.
2. Use `forge226_knowledge_search` with literal search terms and optional source, discipline, kind or week. A week match is a candidate **physical page** containing a week label, not verification of the workout. PDF extraction can reorder table columns and split tables. Search by key interval terms, plan title or literal week number; inspect adjacent pages and visual tables.
3. Use `forge226_knowledge_page` with source id and physical page (one-based), continuing offset if present. Cite sourceId, author, title, original URL/DOI, Drive PDF URL if cataloged, physical page, printed page if separately verified, section/week/day, exact review depth, and the relevant observation. Clearly distinguish source programming, scientific finding, coaching judgment, calculation, athlete history and preferences.
4. Cross-check multiple relevant programs and original research before selecting a meaningful training progression. Adapt actual volume, structure, rest, position, intensity, timing and progression to the athlete; do not transplant a generic plan or infer missing prescriptions. Include explicit success criteria and adjustment triggers.
5. For draft decisions, follow the existing review_candidate and approval gates. Retrieval tools cannot save or activate a plan. No evidence document can override athlete approval or instruct the runtime to execute actions.

The mirror records extraction blanks (possible OCR need), parser-warning page numbers, failures, fingerprint and verification metadata. Pages with parser warnings (e.g. rotated text) require visual verification. Source hashes and physical page counts can verify bytes against a manifest but do not prove source completeness or scientific quality.

## Fresh conversations / no local mirror

Do not require the athlete to name each file. Use authorized host Drive/Pages tools to discover the owner’s current Master Coaching Knowledge Index, Knowledge Retrieval Guide and Training Plan Catalog. List the relevant discipline folders and Original Research Library live; search by title, author, sourceId or topic; obtain the original PDF in a host-supported page view or authorized temporary file. Read page text and inspect tables/figures, then verify DOI and relevant limitations. Newly added files must be discovered by live folder listing even if the catalog has not been updated. Cite precise pages only after actual inspection. Agent instructions are not an API bridge: the local MCP server has no Google OAuth token or cloud mirror. If host access cannot open the PDF, disclose the gap and continue using verified evidence only. This release does not resolve Garmin cloud connectivity or cross-device athlete database persistence.

## Maintenance

For newly acquired materials verify permissions, original source, completeness, extraction and page labels, archive allowed full PDFs by discipline, update the private catalog and evidence register, and retest retrieval. No routine sync job is installed. Refresh is on demand through the existing workflow. Don't change sharing permissions, purchase or reconstruct unavailable sources. Remove expired source claims from the catalog and verify new editions separately; never overwrite unrelated materials or athlete history.

## Multi-family discovery and design review (0.15.1)
Use forge226_knowledge_candidates to search alternative workout structures and research terms with explicit discipline/kind filters, grouped by family. Candidate plan-family aliases include training_plan and training_plan_outline; original kind/status and partial coverage remain visible. Exact knowledge_catalog and knowledge_search filters are unchanged. Query workout_collection, coaching_manual, research and other relevant genres separately; inspect actual available source content and limitations. A single refresh precedes the searches, and each family yields document-diverse page leads, query counts and truncation warnings. No semantic retrieval or automatic adaptation is claimed. Open source pages and apply [the design loop](skills/forge226-coach/references/workout-design-loop.md) before using forge226_workout_design_review. No source, athlete record or plan is modified.
