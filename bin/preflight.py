"""Offline compatibility check against a temporary database snapshot."""
import json
import sqlite3
import sys
import tempfile
from contextlib import closing
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'server'))
from server import App
from tracker_import import restore
from check_state import validate


def snapshot(path):
    with closing(sqlite3.connect(path.as_uri() + '?mode=ro', uri=True)) as db:
        if db.execute('PRAGMA integrity_check').fetchall() != [('ok',)]:
            raise ValueError('Integrity failure')
        return (db.execute('SELECT * FROM plans ORDER BY athlete,version').fetchall(),
                db.execute('SELECT * FROM active ORDER BY athlete').fetchall())


def check(source):
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp).resolve() / 'copy'
        restore(source, root)
        path = root / 'athletes.sqlite3'
        before = snapshot(path)
        app = App(root)
        try:
            athlete, = app.store.athletes()
            aid = athlete['id']
            active = app.store.active_version(aid)
            result = validate(app.store.plan(aid)['state'])
            with app.store.db() as db:
                versions = [r[0] for r in db.execute(
                    'SELECT version FROM plans WHERE athlete=? ORDER BY version', (aid,))]
            for version in versions:
                app.store.plan(aid, version)['state']
            report = app.call('forge226_coaching_report', {'athlete_id': aid})
            if len(report['weeks']) != 8 or before != snapshot(path):
                raise ValueError('Compatibility failure')
            return dict(activeVersion=active, versions=len(versions),
                        contiguous=versions == list(range(1, len(versions)+1)),
                        plansPreserved=True, validationErrors=len(result['errors']),
                        warnings=len(result.get('coachingWarnings', [])))
        finally:
            app.garmin.close()
            app.strava.close()


if __name__ == '__main__':
    if len(sys.argv) != 2:
        sys.exit('Usage: python3 -B bin/preflight.py PATH_TO_DATABASE')
    try:
        receipt = check(sys.argv[1])
    except Exception as exc:
        sys.exit('Preflight failed. Hold installation. ' + type(exc).__name__)
    print(json.dumps(receipt))
    if receipt['validationErrors'] or not receipt['contiguous']:
        sys.exit(1)
