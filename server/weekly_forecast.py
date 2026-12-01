"""Build a coverage-aware baseline for a weekly training prescription."""
import argparse
from collections import defaultdict
from datetime import date, datetime, timedelta
import json
from statistics import median
from zoneinfo import ZoneInfo

from analysis import duplicates, finite

SPORTS = ('Swim', 'Bike', 'Run', 'Strength', 'Other')
METERS_PER_MILE = 1609.344
DAY = timedelta(days=1)
WEEK = timedelta(days=7)


def _monday(d):
    return d - timedelta(days=d.weekday())


def _measure(rows):
    minutes = sum(r['durationSeconds'] for r in rows) / 60
    distances = [r.get('distanceMeters') for r in rows]
    distance = sum(distances) if distances and all(finite(v) and v > 0 for v in distances) else None
    return {'minutes': round(minutes, 2), 'miles': round(distance / METERS_PER_MILE, 2) if distance is not None else None,
            'records': len(rows), 'days': len({r['date'] for r in rows})}


def _coverage_days(receipts, earliest, through, timezone):
    covered = set()
    for receipt in receipts:
        if not receipt.get('complete') or not receipt.get('pages') or receipt.get('method') != 'official Personal API':
            continue
        try:
            start = date.fromisoformat(receipt['coverage']['first'])
            finish = date.fromisoformat(receipt['coverage']['last'])
            stamp = datetime.fromisoformat(receipt['syncedAt'])
            if stamp.tzinfo is None:
                continue
        except (ValueError, KeyError, TypeError):
            continue
        start = max(start, earliest)
        # A sync on Sunday can miss sessions completed later that day.
        end = min(finish, through, stamp.astimezone(timezone).date() - DAY)
        covered.update(start+timedelta(days=i) for i in range((end-start).days+1))
    return covered


def _reported_run(report, previous_start):
    if report is None:
        return None
    if not isinstance(report, dict) or report.get('weekStart') != str(previous_start):
        raise ValueError('Athlete-confirmed totals must be for the previous Monday–Sunday week.')
    out = {}
    for key in ('miles', 'minutes', 'days'):
        value = report.get(key)
        if value is not None and (not finite(value) or value < 0 or (key == 'days' and (int(value) != value or value > 7))):
            raise ValueError('Supply nonnegative athlete-confirmed totals and zero to seven run days.')
        out[key] = value
    if out['miles'] is None and out['minutes'] is None:
        raise ValueError('Supply athlete-confirmed run mileage or minutes.')
    return {'weekStart':str(previous_start), 'source':'athlete confirmed', **out}


def _run_comparison(proposed, anchor, observed):
    if not isinstance(proposed, dict):
        raise ValueError('Supply proposed mileage, minutes and run days as an object.')
    result = {}
    for key in ('miles', 'minutes', 'days'):
        if key not in proposed or proposed[key] is None:
            continue
        value = proposed[key]
        if not finite(value) or value < 0 or (key=='days' and (value>7 or int(value)!=value)):
            raise ValueError('Check the proposed run total and days.')
        reference = (anchor or {}).get(key)
        minimum = observed[key]
        result[key] = {
            'proposed': value,
            'anchor': reference,
            'delta': round(value-reference, 2) if reference is not None else None,
            'percentChange': round(100*(value/reference-1), 1) if reference else None,
            'belowRecorded': minimum is not None and value < minimum
        }
    return result


def forecast(rows, receipts, timezone, target_week, today, reported_run=None, proposed_run=None):
    """Use the last closed week as a hold-volume reference, with repeatability context."""
    start = _monday(date.fromisoformat(target_week))
    first = start - 4*WEEK
    previous = start - WEEK
    last_closed = min(start, _monday(today)) - DAY
    tz = ZoneInfo(timezone)
    covered = _coverage_days(receipts, first, last_closed, tz)
    selected = [r for r in rows if str(first)<=r['date']<=str(last_closed) and r['sport'] in SPORTS]
    clean, duplicate_candidates = duplicates(selected)
    possible_duplicate_ids = {item['keptForSummary'] for item in duplicate_candidates}
    provisional_run_weeks = {
        _monday(date.fromisoformat(r['date'])) for r in clean
        if r['sport'] == 'Run' and r['id'] in possible_duplicate_ids
    }
    by_week = defaultdict(list)
    for item in clean:
        by_week[_monday(date.fromisoformat(item['date']))].append(item)

    weeks = []
    for i in range(4):
        week = first+i*WEEK
        group = by_week[week]
        missing = [str(week+timedelta(days=j)) for j in range(7) if week+timedelta(days=j) not in covered]
        run = sorted((r for r in group if r['sport']=='Run'), key=lambda r:r['startTime'])
        by_sport = {sport:_measure([r for r in group if r['sport']==sport]) for sport in SPORTS if any(r['sport']==sport for r in group)}
        by_sport['Run'] = _measure(run)
        weeks.append({'weekStart':str(week),'weekEnd':str(week+6*DAY),
                      'coverage':'garmin-window' if not missing else 'incomplete-or-unverified',
                      'unverifiedDates':missing,'provisionalRunTotals':week in provisional_run_weeks,'sports':by_sport,
                      'runs':[{'date':r['date'],'name':r.get('name'),**_measure([r])} for r in run]})
    latest = weeks[-1]
    observed = latest['sports']['Run']
    anchor = _reported_run(reported_run, previous)
    if anchor is None and latest['coverage']=='garmin-window' and observed['records'] and not latest['provisionalRunTotals']:
        anchor = {'weekStart':str(previous),'source':'Garmin recorded', **{k:observed[k] for k in ('miles','minutes','days')}}
    if anchor and date.fromisoformat(latest['weekEnd'])>last_closed:
        raise ValueError('The proposed baseline week has not ended yet.')
    older = [
        w['sports']['Run'] for w in weeks[:-1]
        if w['coverage'] == 'garmin-window' and w['sports']['Run']['records'] and not w['provisionalRunTotals']
    ]
    repeatability = {k:round(median(v),2) if (v:=[w[k] for w in older if w[k] is not None]) else None
                     for k in ('miles','minutes','days')}
    comparison = _run_comparison({} if proposed_run is None else proposed_run, anchor, observed)
    review = []
    for key, value in comparison.items():
        if value['percentChange'] is not None and value['percentChange'] <= -20:
            review.append(f'Proposed run {key} is at least 20% below the last-week reference.')
        elif anchor is None and value['belowRecorded']:
            review.append(f'Proposed run {key} is below even the available last-week records.')
    if anchor is None:
        status = 'needs-complete-week'
        guidance = 'Use recorded totals as a lower bound. Refresh Garmin or confirm the missing workouts and weekly totals before prescribing a definitive weekly target.'
    else:
        status = 'reference-ready'
        guidance = 'Start with a repeat of the last-week run volume and frequency if recent weeks, recovery and availability support it. Compare the prior weeks before progressing. Choose one meaningful progression in either volume or intensity.'
    if review:
        guidance += ' Explain the reduction with a specific taper, recovery, travel, or availability reason before recommending it.'
    return {'targetWeek':str(start),'status':status,'priorWeeks':weeks,'runReference':anchor,
            'earlierRunMedian':repeatability,'earlierRunWeeks':len(older),
            'proposedRunComparison':comparison,'reductionReview':review,
            'duplicateCandidates':duplicate_candidates,
            'note':'Coverage reflects successful Garmin activity retrieval, subject to device sync and off-device training. Records and distinct run days are reported separately.',
            'guidance':guidance}


def from_app(app, aid, week=None, reported_run=None, proposed_run=None):
    store = app.store
    athlete = store.athlete(aid)
    today = datetime.now(ZoneInfo(athlete['timezone'])).date()
    rows = app.enabled_records(aid)
    receipts = []
    prefs = {r['provider']:r for r in store.source_preferences(aid)}
    garmin = prefs.get('garmin',{})
    manual = prefs.get('manual',{}).get('enabled')
    if garmin.get('enabled',True) and garmin.get('mode')!='requested' and (not manual or garmin.get('enabled')):
        with store.db() as db:
            receipts = [json.loads(row[0]) for row in db.execute(
                "SELECT receipt FROM imports WHERE athlete=? AND source='garmin'", (aid,))]
        latest = store.provider_sync(aid,'garmin')
        if latest:
            receipts.append(latest)
    return forecast(rows,receipts,athlete['timezone'],week or str(today),today,reported_run,proposed_run)


if __name__ == '__main__':
    from server import App
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--athlete')
    parser.add_argument('--week',help='Any date in the target week (YYYY-MM-DD)')
    parser.add_argument('--reported-run',type=json.loads,help='Athlete-confirmed prior week totals as JSON')
    parser.add_argument('--proposed-run',type=json.loads,help='Proposed minutes, miles and run days as JSON')
    args = parser.parse_args()
    app = App()
    athletes = app.store.athletes()
    if not args.athlete and len(athletes)!=1:
        parser.error('Select an athlete with --athlete.')
    print(json.dumps(from_app(app,args.athlete or athletes[0]['id'],args.week,args.reported_run,args.proposed_run)))
