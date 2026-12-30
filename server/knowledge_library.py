"""Owner-private, local coaching-library retrieval; never contacts Drive or changes plans.

An explicit root is configured by the owner outside the distributable package.
The mirrored folder is the source of truth. The cache is disposable and only
stores page text and metadata, never athlete records or credentials.
"""
from __future__ import annotations

import csv
import hashlib
import importlib.util
import json
import logging
import os
import re
import sqlite3
import sys
import unicodedata
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path, PurePosixPath

CATALOG_NAME = 'Forge226 Source Catalog.csv'
CACHE_NAME = 'coaching-library-v2.sqlite3'
MAX_PDF_BYTES = 80 * 1024 * 1024
MAX_PAGES = 800
MAX_PAGE_CHARS = 80_000
MAX_RETURN_CHARS = 12_000
MAX_RESULTS = 30
FIELDS = ('sourceId', 'title', 'author', 'year', 'kind', 'discipline', 'driveUrl',
          'originalUrl', 'relativePath', 'status', 'verifiedOn', 'pageCount',
          'programWeeks', 'notes', 'sha256')
COMPLETE = {'Complete — Original PDF', 'Complete — Converted PDF',
            'Complete — Previously Archived'}
FOLDERS = {
    '01': 'triathlon', '02': 'swim', '03': 'bike', '04': 'run', '05': 'strength',
    '06': 'block', '07': 'recovery', '08': 'fuel', '09': 'race',
    '10': 'analytics', '11': 'methods', '12': 'workouts',
}
ALIASES = {'swimming': 'swim', 'cycling': 'bike', 'running': 'run',
           'triathlon and multisport': 'triathlon', 'multisport': 'triathlon',
           'strength and mobility': 'strength', 'nutrition': 'fuel',
           'periodization': 'block', 'training science': 'block',
           'race strategy': 'race', 'performance analytics': 'analytics'}
HOST_FALLBACK = (
    'Use the authorized host Drive connector: discover the current Master '
    'Coaching Knowledge Index and Training Plan Catalog, list relevant '
    'discipline folders live, open the actual source bytes/page view and verify '
    'the page/week against the original. Do not infer ingestion from an upload. '
    'If host access is absent, disclose the gap.'
)


def normalize_path(value):
    return unicodedata.normalize('NFC', str(value).strip().replace('\\', '/'))


def canonical_discipline(value, fallback=''):
    text = str(value or '').strip().casefold()
    direct = ALIASES.get(text, text)
    categories = set(FOLDERS.values()) | {'other'}
    if direct in categories:
        return direct
    # Catalog discipline cells can be specific topics ("Cycling / durability").
    # Retain the original label separately and normalize the routing category.
    head = re.split(r'\s*[|/:—–]\s*', text, maxsplit=1)[0].strip()
    candidate = ALIASES.get(head, head)
    return candidate if candidate in categories else (fallback or direct)


def canonical_kind(value):
    text = re.sub(r'[\s-]+', '_', str(value or '').strip().casefold())
    return {'plan':'training_plan','trainingplan':'training_plan',
            'paper':'research','study':'research'}.get(text,text)


def guessed_metadata(rel):
    parts = PurePosixPath(rel).parts
    code = parts[0][:2] if parts else ''
    kind = 'research' if code == '13' else 'resource'
    if kind == 'research' and len(parts) > 1:
        code = parts[1][:2]
    return {'title': PurePosixPath(rel).stem, 'kind': kind,
            'discipline': FOLDERS.get(code, 'other'),
            'status': 'Pending Verification'}


def _root(data_root):
    cfg = data_root / 'knowledge-library.json'
    if cfg.exists():
        payload = json.loads(cfg.read_text(encoding='utf-8'))
        value = payload.get('root')
    else:
        value = os.environ.get('FORGE226_KNOWLEDGE_ROOT')
    if not isinstance(value, str) or not value.strip():
        return None
    path = Path(value).expanduser()
    return path.resolve(strict=True) if path.is_dir() else None


def _configured_parser(data_root):
    # Optional dependency lives outside the release and athlete store database.
    # Only the explicitly designated owner-private dependency directory is loaded.
    dep = data_root / 'knowledge-pdf-dependencies'
    if dep.is_dir() and str(dep) not in sys.path:
        sys.path.append(str(dep))
    return importlib.util.find_spec('pypdf') is not None


class ExtractedPages(list):
    """Page text plus explicit parser uncertainty."""
    def __init__(self):
        super().__init__()
        self.warnings = []


class _PdfWarnings(logging.Handler):
    def __init__(self):
        super().__init__(logging.WARNING)
        self.had_warning = False
    def emit(self, record):
        self.had_warning = True


def extract_pdf(path, max_pages=MAX_PAGES):
    from pypdf import PdfReader
    pages = ExtractedPages()
    logger = logging.getLogger('pypdf')
    previous_propagate = logger.propagate
    collector = _PdfWarnings()
    logger.addHandler(collector)
    # Do not print raw parser/font objects outside the private cache. Only
    # disclose that the physical page requires visual verification.
    logger.propagate = False
    try:
        reader = PdfReader(path, strict=False)
        if reader.is_encrypted:
            raise ValueError('Encrypted PDF; use authorized unlocked copy')
        if len(reader.pages) > max_pages:
            raise ValueError('Page limit exceeded; split authorized source or verify in host')
        for i, page in enumerate(reader.pages, 1):
            prior_warning = collector.had_warning
            collector.had_warning = False
            try:
                text = page.extract_text(extraction_mode='layout',
                                         layout_mode_strip_rotated=False) or ''
            except (ValueError, TypeError, KeyError, RuntimeError):
                text = page.extract_text() or ''
                collector.had_warning = True
            if len(text) > MAX_PAGE_CHARS:
                raise ValueError('Page text exceeds safe indexing limit; verify in host')
            if prior_warning or collector.had_warning:
                pages.warnings.append(i)
            pages.append(text)
        return pages
    finally:
        logger.removeHandler(collector)
        logger.propagate = previous_propagate


def digest_file(path):
    h = hashlib.sha256()
    with path.open('rb') as file:
        for chunk in iter(lambda: file.read(1024 * 1024), b''):
            h.update(chunk)
    return h.hexdigest()


def week_match(text, week):
    """Literal labels (including letter-spaced designs), or printed table row.
    Return a candidate and match kind; never infer a week from a page number.
    """
    digits = r"\s*".join(str(week))
    label = re.search(r'(?<![a-z])(?:w\s*e\s*e\s*k|wk)\s*[:#.-]?\s*0?'
                      + digits + r'(?!\d)', text, flags=re.I)
    if label:
        return label, 'literal-week-label'
    weekdays = sum(bool(re.search(r'\b'+d+r'\b', text, re.I)) for d in (
        'mon(?:day)?','tue(?:sday)?','wed(?:nesday)?','thu(?:rsday)?',
        'fri(?:day)?','sat(?:urday)?','sun(?:day)?'))
    if weekdays >= 3 and re.search(r'\bweeks?\b', text, re.I):
        row = re.search(r'(?m)^[ \t]*0?'+str(week)+r'(?=[ \t]{2,}|[ \t]*\|)', text)
        if row:
            return row, 'candidate-table-row'
    return None, None


class Library:
    def __init__(self, data_root, extractor=None):
        self.data_root = Path(data_root)
        self.extractor = extractor
        try:
            self.root = _root(self.data_root)
        except (OSError, ValueError, TypeError, AttributeError):
            self.root = None
        self.parser = bool(extractor or _configured_parser(self.data_root))

    def status(self):
        return {'configured': bool(self.root), 'pdfParserAvailable': self.parser,
                'mode': 'local-mirrored-folder; refresh on each retrieval',
                'hostFallback': HOST_FALLBACK,
                'cloudSync': False,
                'note': 'No Drive API token, background polling, OCR, upload or permission change. '
                        'Physical PDF pages are one-based; printed page labels may differ.'}

    def _require(self):
        if not self.root:
            raise ValueError('Local coaching-library root unavailable. ' + HOST_FALLBACK)
        if not self.parser:
            raise ValueError('Optional PDF parser unavailable. See KNOWLEDGE-LIBRARY.md. ' + HOST_FALLBACK)

    def _paths(self):
        # Do not follow symlinks, hidden paths, or folders outside the owner scope.
        def fail(exc):
            raise OSError('Library scan incomplete; existing cache retained') from exc
        for parent, dirs, names in os.walk(self.root, followlinks=False, onerror=fail):
            parent = Path(parent)
            dirs[:] = sorted(d for d in dirs if not d.startswith('.') and
                             not (parent / d).is_symlink())
            for name in sorted(names):
                path = parent / name
                if not name.startswith('.') and not path.is_symlink() and path.is_file():
                    yield path

    def _catalog(self, paths):
        entries = {}
        warnings = []
        catalogs = [path for path in paths if path.name == CATALOG_NAME]
        if len(catalogs) > 1:
            warnings.append('Multiple catalogs; metadata conflicts are not resolved by guessing.')
        for path in catalogs:
            try:
                if path.stat().st_size > 5 * 1024 * 1024:
                    raise ValueError('Catalog too large')
                with path.open(encoding='utf-8-sig', newline='') as file:
                    data = csv.DictReader(file)
                    if 'relativePath' not in (data.fieldnames or []):
                        raise ValueError('Missing relativePath column')
                    for row in data:
                        key = normalize_path(row.get('relativePath', ''))
                        p = PurePosixPath(key)
                        if not key or p.is_absolute() or '..' in p.parts:
                            continue
                        meta = {k: (row.get(k) or '').strip()[:3000] for k in FIELDS}
                        if key in entries and entries[key] != meta:
                            entries[key] = None
                            warnings.append('Conflicting catalog row: ' + key)
                        else:
                            entries[key] = meta
            except (OSError, UnicodeError, csv.Error, ValueError):
                warnings.append('Catalog unreadable or invalid: ' + path.name)
        return entries, warnings

    def _connect(self):
        cache = self.data_root / CACHE_NAME
        if cache.is_symlink():
            raise ValueError('Refusing symlinked private library cache')
        conn = sqlite3.connect(cache, timeout=20)
        os.chmod(cache, 0o600)
        conn.row_factory = sqlite3.Row
        conn.executescript("""
            CREATE TABLE IF NOT EXISTS documents(
              id TEXT PRIMARY KEY, path TEXT UNIQUE NOT NULL, signature TEXT NOT NULL,
              sha256 TEXT, metadata TEXT NOT NULL, page_count INTEGER NOT NULL,
              blank_pages TEXT NOT NULL, warning_pages TEXT NOT NULL, error TEXT
            );
            CREATE TABLE IF NOT EXISTS pages(
              document_id TEXT NOT NULL REFERENCES documents(id), page INTEGER NOT NULL,
              content TEXT NOT NULL, PRIMARY KEY(document_id,page)
            );
        """)
        return conn

    def _metadata(self, rel, entries):
        base = guessed_metadata(rel)
        fallback_discipline = base['discipline']
        row = entries.get(normalize_path(rel))
        if row:
            base.update({k: v for k, v in row.items() if v})
        base['disciplineLabel'] = base['discipline']
        base['kindLabel'] = base['kind']
        base['discipline'] = canonical_discipline(base['discipline'], fallback_discipline)
        base['kind'] = canonical_kind(base['kind'])
        base['catalogMatched'] = bool(row)
        base['relativePath'] = rel
        return base

    def sync(self):
        self._require()
        paths = list(self._paths())
        entries, warnings = self._catalog(paths)
        live_ids = set()
        changed = 0
        with closing(self._connect()) as conn, conn:
            for path in paths:
                if path.suffix.casefold() != '.pdf':
                    continue
                rel = path.relative_to(self.root).as_posix()
                docid = 'local-' + hashlib.sha256(normalize_path(rel).encode()).hexdigest()[:24]
                live_ids.add(docid)
                meta = self._metadata(rel, entries)
                metadata = json.dumps(meta, sort_keys=True, ensure_ascii=False)
                old = conn.execute('SELECT * FROM documents WHERE id=?', (docid,)).fetchone()
                signature = "unavailable"
                sha = None
                pages = []
                blank = []
                warning_pages = []
                error = None
                try:
                    stat = path.stat()
                    signature = f'{stat.st_size}:{stat.st_mtime_ns}'
                    if stat.st_size > MAX_PDF_BYTES:
                        raise ValueError('PDF exceeds 80 MiB safe indexing limit')
                    # A metadata-only update does not need a repeated PDF parse, but
                    # errors are retried on subsequent retrievals (e.g. unhydrated file).
                    if old and not old['error'] and old['signature'] == signature:
                        if old['metadata'] != metadata:
                            conn.execute('UPDATE documents SET metadata=? WHERE id=?',
                                         (metadata, docid))
                        continue
                    sha = digest_file(path)
                    pages = (self.extractor or extract_pdf)(path)
                    if not isinstance(pages, list) or len(pages) > MAX_PAGES or any(
                            not isinstance(p, str) or len(p) > MAX_PAGE_CHARS for p in pages):
                        raise ValueError('Invalid page extraction')
                    if not pages:
                        raise ValueError('No pages in PDF')
                    blank = [i for i, p in enumerate(pages, 1) if not p.strip()]
                    warning_pages = getattr(pages, "warnings", [])
                    after = path.stat()
                    if (after.st_size, after.st_mtime_ns) != (stat.st_size, stat.st_mtime_ns):
                        raise ValueError('Source changed during indexing; retry')
                except Exception as exc:
                    # Avoid dumping remote paths, parser internals or source content in errors.
                    error = f'{type(exc).__name__}: PDF extraction unavailable; verify source and retry'
                    pages, blank, warning_pages = [], [], []
                conn.execute('DELETE FROM pages WHERE document_id=?', (docid,))
                conn.execute('INSERT OR REPLACE INTO documents VALUES(?,?,?,?,?,?,?,?,?)',
                             (docid, rel, signature, sha, metadata, len(pages),
                              json.dumps(blank), json.dumps(warning_pages), error))
                conn.executemany('INSERT INTO pages VALUES(?,?,?)',
                                 ((docid, i, p) for i, p in enumerate(pages, 1)))
                # Persist each completed document so an interrupted first scan can resume.
                conn.commit()
                changed += 1
            # An unavailable root is rejected above; only remove entries on a
            # successful scan. Removed PDFs never appear as current evidence.
            for row in conn.execute('SELECT id FROM documents').fetchall():
                if row['id'] not in live_ids:
                    conn.execute('DELETE FROM pages WHERE document_id=?', (row['id'],))
                    conn.execute('DELETE FROM documents WHERE id=?', (row['id'],))
            docs = conn.execute('SELECT * FROM documents ORDER BY path').fetchall()
            count = len(docs)
            failures = [self._public(d) for d in docs if d['error']]
            blanks = sum(len(json.loads(d['blank_pages'])) for d in docs)
            warnings_count = sum(len(json.loads(d['warning_pages'])) for d in docs)
            dups = conn.execute('SELECT sha256, COUNT(*) n FROM documents WHERE sha256 IS NOT NULL '
                                'GROUP BY sha256 HAVING COUNT(*)>1').fetchall()
            return {**self.status(), 'documents': count, 'reindexed': changed,
                    'indexed': count - len(failures), 'failed': failures[:MAX_RESULTS],
                    'failureCount': len(failures), 'blankTextPages': blanks,
                    'parserWarningPages': warnings_count,
                    'duplicateContentGroups': len(dups), 'catalogWarnings': warnings,
                    'refreshedAt': datetime.now(timezone.utc).isoformat()}

    def _public(self, row):
        meta = json.loads(row['metadata'])
        expected = meta.get('sha256', '').casefold()
        hash_match = (row['sha256'] == expected) if expected else None
        page_expect = meta.get('pageCount', '')
        page_match = (str(row['page_count']) == page_expect) if page_expect.isdigit() else None
        status = meta.get('status', 'Pending Verification')
        return {**meta, 'id': row['id'], 'physicalPageCount': row['page_count'],
                'indexedSha256': row['sha256'], 'catalogHashMatches': hash_match,
                'catalogPageCountMatches': page_match,
                'catalogClaimsComplete': status in COMPLETE,
                'contentVerifiedAgainstCatalog': (hash_match is True and page_match is not False
                                                  and not row['error']),
                'blankTextPages': json.loads(row['blank_pages']),
                'parserWarningPages': json.loads(row['warning_pages']), 'error': row['error'],
                'freshness': 'local mirror; verify Drive if cloud revision is uncertain'}

    def catalog(self, discipline='', kind='', limit=MAX_RESULTS, offset=0):
        receipt = self.sync()
        if type(offset) != int or offset < 0 or type(limit) != int or not 1 <= limit <= MAX_RESULTS:
            raise ValueError('Use offset >= 0 and limit 1–30')
        with closing(self._connect()) as conn:
            docs = [self._public(row) for row in conn.execute('SELECT * FROM documents ORDER BY path')]
        exact = [d for d in docs if self._matches(d, discipline, kind)]
        return {'documents': exact[offset:offset+limit], 'total': len(exact),
                'nextOffset': offset+limit if offset+limit < len(exact) else None,
                'sync': receipt}

    @staticmethod
    def _matches(doc, discipline, kind):
        return (not discipline or doc['discipline'] == canonical_discipline(discipline)) and (
            not kind or doc['kind'] == canonical_kind(kind))

    @staticmethod
    def _select(docs, source):
        if not source:
            return docs
        matches = [doc for doc in docs if source in (doc['id'], doc.get('sourceId'))]
        if len(matches) > 1:
            raise ValueError('Ambiguous catalog source ID; choose the local id')
        if not matches:
            raise ValueError('Source not found in current local library')
        return matches

    def search(self, query, *, discipline='', kind='', source='', week=None, limit=12):
        receipt = self.sync()
        if type(limit) != int or not 1 <= limit <= MAX_RESULTS:
            raise ValueError('Limit 1–30')
        results = self._search_matches(query, discipline=discipline, kind=kind, source=source, week=week)
        return {'matches': results[:limit], 'totalMatches': len(results), 'sync': receipt,
                'note': 'Week labels and table-row hits are candidates; verify the actual table or surrounding pages. '
                        'Text extraction may reorder tables; inspect the PDF before quoting prescriptions.'}

    def _search_matches(self, query, *, discipline='', kind='', source='', week=None,
                        include_plan_outlines=False):
        if not isinstance(query, str) or len(query) > 500:
            raise ValueError('Query maximum 500 characters')
        if any(not isinstance(x,str) or len(x)>500 for x in (discipline,kind,source)):
            raise ValueError('Filters must be short strings')
        if week is not None and (type(week) != int or not 1 <= week <= 100):
            raise ValueError('Week must be 1–100')
        terms = list(dict.fromkeys(re.findall(r'\w+', query.casefold())))
        if not terms and week is None:
            raise ValueError('Provide a query or training week')
        width = 55
        with closing(self._connect()) as conn:
            docs = self._select([self._public(row) for row in conn.execute('SELECT * FROM documents')], source)
            results = []
            for doc in docs:
                matches_kind = self._matches(doc, discipline, kind)
                # Discovery broadens a plan family to its partial outlines, without
                # changing the exact catalog/search filter or the document metadata.
                if include_plan_outlines and canonical_kind(kind) == 'training_plan':
                    matches_kind = matches_kind or self._matches(doc, discipline, 'training_plan_outline')
                if doc['error'] or not matches_kind:
                    continue
                name = (doc['title'] + ' ' + doc['relativePath']).casefold()
                for row in conn.execute('SELECT page,content FROM pages WHERE document_id=?', (doc['id'],)):
                    body = row['content']
                    low = body.casefold()
                    # Week must appear on the physical page; no hallucinated week-to-page mapping.
                    w, match_kind = week_match(body, week) if week else (None, None)
                    if week and not w:
                        continue
                    if terms and not all(t in low or t in name for t in terms):
                        continue
                    score = sum(min(low.count(t), 10) + 2*(t in name) for t in terms) + (4 if w else 0)
                    start = w.start() if w else next((low.find(t) for t in terms if t in low), 0)
                    excerpt = body[max(0,start-width):start+450].strip()
                    results.append({'source': doc, 'physicalPage': row['page'],
                                    'excerpt': excerpt, 'score': score, 'weekMatchKind': match_kind})
        results.sort(key=lambda x: (-x['score'], x['source']['relativePath'], x['physicalPage']))
        return results

    def candidates(self, request):
        """Search multiple concept families once per refresh; diversify by document.
        The query set is supplied by the coach, not semantic/LLM extraction.
        Results are page leads, never transcriptions of a validated workout.
        """
        if not isinstance(request,dict) or set(request)-{'families','limitPerFamily'}:
            raise ValueError('Provide families and optional limitPerFamily')
        families=request.get('families')
        limit=request.get('limitPerFamily',6)
        if not isinstance(families,list) or not 1<=len(families)<=8:
            raise ValueError('Provide 1–8 search families')
        if type(limit)!=int or not 1<=limit<=8:
            raise ValueError('Use limitPerFamily 1–8')
        total_queries=0
        names=set()
        for family in families:
            if not isinstance(family,dict) or set(family)!={'family','queries'}:
                raise ValueError('Each family needs a name and queries')
            name=family['family']
            if not isinstance(name,str) or not name.strip() or len(name)>120 or name.casefold() in names:
                raise ValueError('Use distinct nonblank search family names')
            names.add(name.casefold())
            queries=family['queries']
            if not isinstance(queries,list) or not 1<=len(queries)<=4:
                raise ValueError('Use 1–4 literal queries per family')
            total_queries+=len(queries)
            if total_queries>20:
                raise ValueError('At most 20 queries per request')
            for q in queries:
                if not isinstance(q,dict) or 'query' not in q or set(q)-{'query','discipline','kind','week'}:
                    raise ValueError('Each query needs query and optional discipline, kind, week')
        receipt=self.sync()
        output=[]
        for family in families:
            found={}
            query_receipts=[]
            for q in family['queries']:
                matches=self._search_matches(**q,include_plan_outlines=True)
                kind=canonical_kind(q.get('kind',''))
                included=(['training_plan','training_plan_outline'] if kind=='training_plan'
                          else [kind] if kind else None)
                query_receipts.append(dict(q,totalMatches=len(matches),
                                           distinctSources=len({h['source']['id'] for h in matches}),
                                           includedKinds=included))
                for hit in matches:
                    key=(hit['source']['id'],hit['physicalPage'])
                    if key not in found or hit['score']>found[key]['score']:
                        found[key]=hit
            ranked=sorted(found.values(),key=lambda h:(-h['score'],h['source']['relativePath'],h['physicalPage']))
            buckets={}
            for hit in ranked:
                buckets.setdefault(hit['source']['id'],[]).append(hit)
            # Keep one lead from each document before another lead from any document.
            # Ranking is lexical and approximate across different queries.
            diversified=[]
            while len(diversified)<limit and any(buckets.values()):
                for hits in buckets.values():
                    if hits and len(diversified)<limit:
                        diversified.append(hits.pop(0))
            output.append(dict(family=family['family'],queries=query_receipts,
                               distinctSources=len(buckets),totalDistinctPages=len(ranked),
                               matches=diversified,truncated=len(ranked)>len(diversified)))
        return dict(families=output,sync=receipt,
                    note='Lexical leads diversified by source, not an exhaustive or ranked coaching recommendation. '
                         'Plan-family queries include partial training plan outlines; inspect actual kind, status and coverage. '
                         'Exact catalog/search filters are unchanged. Search workout collections and coaching manuals separately. '
                         'Inspect the actual page, week/day, adjacent progression and research before use. '
                         'No-match is a query result, not proof of absent evidence; try alternate terms or the host.')

    def page(self, source, page, offset=0):
        self.sync()
        if not isinstance(source, str) or not source or type(page) != int or page < 1 or type(offset) != int or offset < 0:
            raise ValueError('Page is one-based; offset >= 0')
        with closing(self._connect()) as conn:
            doc, = self._select([self._public(r) for r in conn.execute('SELECT * FROM documents')], source)
            row = conn.execute('SELECT content FROM pages WHERE document_id=? AND page=?',
                               (doc['id'], page)).fetchone()
        if not row:
            raise ValueError('Page unavailable; check the source and physical page count')
        content = row['content']
        return {'source': doc, 'physicalPage': page, 'text': content[offset:offset+MAX_RETURN_CHARS],
                'nextOffset': offset+MAX_RETURN_CHARS if offset+MAX_RETURN_CHARS < len(content) else None,
                'requiresVisualVerification': True,
                'note': 'Blank text may indicate image-only page; use authorized host PDF visual/OCR view.'}
