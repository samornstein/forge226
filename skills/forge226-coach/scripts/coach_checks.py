"""Additional deterministic checks for structured plans, including travel."""
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
from math import isclose


def evaluate(state):
    errors, warnings = [], []
    seen = set()
    windows = []
    def instant(value):
        t = datetime.fromisoformat(value.replace('Z', '+00:00'))
        if t.tzinfo is None:
            raise ValueError('Travel and session times require UTC offsets')
        return t

    try:
        for item in state.get('travelWindows', []):
            a,b = instant(item['start']), instant(item['end'])
            if b <= a or type(item['confirmed']) is not bool:
                raise ValueError('Invalid travel interval or confirmation')
            zone = ZoneInfo(item['arrivalZone'])
            windows.append((a,b,item['confirmed'],zone))
        for s in state.get('sessions', []):
            if s.get('sport') in ('Rest','Race'):
                continue
            tag = str(s.get('id',s['date']))
            key = tuple(s.get(k) for k in ('date','slot','sport','minutes','title'))
            if key in seen:
                warnings.append(tag+' possible duplicate')
            seen.add(key)
            if 'swimTotal' in s:
                spec=s['swimTotal']
                parts=[x for x in s['profileSteps'] if 'distance' in x]
                if (s['sport']!='Swim' or not parts or spec['unit'] not in ('m','yd')
                    or any(x['unit']!=spec['unit'] or x['distance']<=0 for x in parts)
                    or not isclose(sum(x['distance'] for x in parts),spec['distance'],abs_tol=.01)):
                    errors.append(tag+' swim distance or unit mismatch')
            if s.get('keySession'):
                for field in ('purpose','successCue','alternative','progression','evidence'):
                    if not isinstance(s.get(field),str) or not s[field].strip():
                        errors.append(tag+' missing '+field)
            t=instant(s['startsAt']) if s.get('startsAt') else None
            if t and t.date().isoformat()!=s['date']:
                errors.append(tag+' local date mismatch')
            for a,b,confirmed,zone in windows:
                arrival=b.astimezone(zone)
                if t and t < b and t+timedelta(minutes=s['minutes']) > a:
                    (errors if confirmed else warnings).append(tag+' overlaps travel')
                elif not t and a.date().isoformat()<=s['date']<=max(b.date(),arrival.date()).isoformat():
                    warnings.append(tag+' verify time against travel')
                if arrival.hour<6 and s['date']==arrival.date().isoformat() and s.get('slot')=='AM':
                    warnings.append(tag+' overnight arrival: verify sleep opportunity and surrounding load')
    except (TypeError, ValueError, KeyError, AttributeError,OverflowError) as exc:
        errors.append('Invalid coaching fields: '+str(exc))
    return {'errors':errors,'warnings':warnings}
