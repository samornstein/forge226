"""Local review layer. No network calls, no changes to plans or source records."""
from datetime import date, timedelta
from statistics import median
from uuid import uuid4
from math import isfinite
import json

from analysis import duplicates
from tracker import entries, recovery_days

ROUTES = {
    'audit': 'Personal OS — Project knowledge index | Forge226 coaching audit brief | Master coaching knowledge index | athlete handoff',
    'run': 'Running: evidence, programming and workout design | Running Workouts',
    'bike': 'Cycling coaching reference | Triathlon Cycling Workouts',
    'swim': 'Swimming and Triathlon Swim Coaching | 23Weeks',
    'race': 'Race Strategy and Rehearsal | Triathlon and Multisport',
    'block': 'Periodization & Training Science | Cross-discipline workout design',
    'recovery': 'Recovery, Readiness | Performance Analytics',
    'travel': 'Operating manual | Calendar and latest reservation times',
    'strength': 'Strength, Mobility and Injury Risk',
    'fuel': 'Endurance Nutrition, Hydration and Gut Training',
    'methods': 'Coaching Methodologies | Curated research bibliography',
}
FIELDS = ('topic','decision','evidence','why','expected','reviewOn','source')
def record(store, aid, item):
    """Immutable, athlete-scoped records. Supersede by ID instead of overwriting."""
    store.athlete(aid)
    if set(item)-set(FIELDS)-{'supersedes','outcome','version','confirmed'}:
        raise ValueError('Unknown coaching field')
    if item.get('confirmed') is not True:
        raise ValueError('Confirm before recording a coaching decision')
    for k in FIELDS:
        v=item.get(k)
        if not isinstance(v,str) or not v.strip() or len(v)>800:
            raise ValueError('Missing or oversized '+k)
    if item['topic'] not in ROUTES:
        raise ValueError('Unknown topic')
    date.fromisoformat(item['reviewOn'])
    if not isinstance(item.get('outcome',''),str) or len(item.get('outcome',''))>800:
        raise ValueError('Invalid outcome')
    entries(store,aid)
    with store.db() as db:
        db.execute('BEGIN IMMEDIATE')
        row=db.execute('SELECT version FROM active WHERE athlete=?',(aid,)).fetchone()
        version=row[0] if row else None
        if 'version' not in item or item['version']!=version or isinstance(item['version'],bool):
            raise ValueError('Recheck active version')
        old=item.get('supersedes')
        if old is not None:
            history=[json.loads(r[0]) for r in db.execute("SELECT value FROM tracking_notes WHERE athlete=? AND kind='decision'",(aid,))]
            if not any(x['id']==old and x['topic']==item['topic'] for x in history) or any(x.get('supersedes')==old for x in history):
                raise ValueError('Unknown or superseded decision')
        from store import now
        entry=dict(item,id=uuid4().hex,at=now())
        db.execute("INSERT INTO tracking_notes VALUES(?,?,?,?)",(aid,'decision',entry['id'],json.dumps(entry)))
    return entry

def context(store, aid, topic='audit', as_of=None, notes=None):
    if topic not in ROUTES:
        raise ValueError('Use one of '+', '.join(ROUTES))
    store.athlete(aid)
    history=list((notes if notes is not None else entries(store,aid)).get('decision',{}).values())
    replaced={x.get('supersedes') for x in history}
    current=[dict(x,due=x['reviewOn']<=(as_of or date.today().isoformat())) for x in history
             if x['id'] not in replaced and (topic=='audit' or x['topic'] in (topic,'audit'))]
    config=store.root/'coaching-sources.json'
    sources=[]
    issue=None
    try:
      if config.is_file():
        from urllib.parse import urlsplit
        registry=json.loads(config.read_text())
        for x in registry.get(aid,[]):
            if x['topic'] not in ('audit',topic):
                continue
            url=urlsplit(x['url'])
            if url.scheme!='https' or url.netloc not in ('drive.google.com','docs.google.com','chatgpt.com','doi.org') or url.query:
                raise ValueError('Invalid private source link')
            verified=date.fromisoformat(x['verifiedOn'])
            age=(date.fromisoformat(as_of) if as_of else date.today())-verified
            if age.days<0 or not url.path.strip('/'):
                raise ValueError('Invalid source date or link')
            source={k:x[k] for k in ('topic','title','url','verifiedOn')}
            source['reviewDue']=age.days>=30
            if isinstance(x.get('summary'),str):
                source['cachedSummary']=x['summary'][:1200]
            sources.append(source)
    except (ValueError, TypeError, AttributeError, KeyError, OSError):
        sources=[]
        issue='Private registry unavailable or malformed. Use connected discovery and verify sources.'
    return dict(topic=topic,lookup=ROUTES[topic],sources=sources,registryWarning=issue,
                instructions='Use authorized host connectors. Verify title, date and access. These pointers do not prove retrieval.',
                decisions=sorted(current,key=lambda x:x['at'],reverse=True))

def valid(x):
    return isinstance(x,(int,float)) and not isinstance(x,bool) and isfinite(x)

def series(readings, end):
    result=[]
    for src in sorted({r.get('source') or 'unknown' for r in readings}):
        for k in ('sleepHours','hrvMs','restingHr','bodyBatteryLatest'):
            vals={date.fromisoformat(r['date']):r[k] for r in readings
                  if (r.get('source') or 'unknown')==src and valid(r.get(k)) and r['date']<=str(end)}
            if not vals:
                continue
            recent=[v for d,v in vals.items() if 0<=(end-d).days<7]
            prior=[v for d,v in vals.items() if 7<=(end-d).days<35]
            result.append(dict(source=src,metric=k,last=str(max(vals)),days=len(recent),baselineDays=len(prior),
                               median7=median(recent) if len(recent)>=4 else None,
                               medianPrior28=median(prior) if len(prior)>=14 else None))
    return result

def report(state, activities, wellness, details, end):
    start=end-timedelta(days=55)
    acts,dupes=duplicates([a for a in activities if str(start)<=a['date']<=str(end)])
    weeks=[]
    for n in range(8):
        a=start+timedelta(days=7*n)
        b=a+timedelta(days=6)
        sports={}
        for rows,key in [(state.get('sessions',[]),'planned'),(acts,'logged')]:
            for r in rows:
                if not str(a)<=r['date']<=str(b) or r['sport']=='Rest':
                    continue
                v=r.get('minutes') if key=='planned' else r.get('durationSeconds')
                if valid(v):
                    bucket=sports.setdefault(r['sport'],{})
                    bucket[key]=round(bucket.get(key,0)+v/(60 if key=='logged' else 1),2)
        weeks.append(dict(start=str(a),end=str(b),sports=sports))
    fit=[]
    for r in sorted(acts,key=lambda x:x['date'],reverse=True):
        detail=details.get(r['id']) or {}
        laps=detail.get('laps') or []
        channels={}
        for key in ('averagePower','averageHr','averageSpeed'):
            values=[x[key] for x in laps if valid(x.get(key))]
            if values:
                channels[key]=dict(count=len(values),first=values[0],last=values[-1],median=median(values))
        fit.append(dict(id=r['id'],date=r['date'],sport=r['sport'],decoded=bool(detail),laps=len(laps),channels=channels))
    blocks=[{k:b.get(k) for k in ('startDate','endDate','focus','progressIf','repeatIf','reduceIf')} for b in state.get('trainingBlocks',[])]
    return dict(asOf=str(end),version=state.get('version'),weeks=weeks,blocks=blocks,duplicates=len(dupes),
                wellness=series(recovery_days(wellness),end),activities=fit,
                caution='Logged minutes are observations, not coverage. Missing is unknown. Compare matching work laps only. No inferred readiness score.')


def compare_laps(detail, indexes, channel):
    """Explicit, one-based work lap selection. Never count recoveries by default."""
    if channel not in ('averagePower','averageSpeed','averageHr'):
        raise ValueError('Choose averagePower, averageSpeed or averageHr')
    laps=detail.get('laps') or []
    if (not isinstance(indexes,list) or len(indexes)<2 or
        any(type(i)!=int or not 1<=i<=len(laps) for i in indexes) or
        indexes!=sorted(set(indexes))):
        raise ValueError('Select at least two distinct work laps in chronological order')
    chosen=[laps[i-1] for i in indexes]
    if any(not valid(x.get(k)) or x[k]<=0 for x in chosen for k in ('durationSeconds',channel)):
        return {'available':False,'reason':'Selected laps lack duration or signal'}
    seconds=sum(x['durationSeconds'] for x in chosen)
    values=[x[channel] for x in chosen]
    avg=sum(x[channel]*x['durationSeconds'] for x in chosen)/seconds
    return dict(available=True,channel=channel,laps=indexes,seconds=seconds,weightedMean=avg,
                firstToLastPct=100*(values[-1]/values[0]-1),rangePct=100*(max(values)-min(values))/avg,
                caution='Descriptive only. Check terrain, interval design, conditions and stop time before inference.')
