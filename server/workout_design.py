"""Read-only design comparison. Validates supplied evidence receipts and dose arithmetic,
not the truth of a citation, applicability of a study, or physiological safety.
"""
from math import isfinite
from plan_workflow import expand_steps

MODES = {'keep', 'adopt', 'adapt', 'replace'}
ROLES = {'warmup', 'work', 'recovery', 'easy', 'cooldown', 'technique', 'other'}
ACCESS = {'full', 'partial', 'abstract', 'indexed', 'restricted', 'unavailable'}
RESEARCH_DEPTH = {'full', 'partial', 'abstract'}
SPORTS = {'Run', 'Bike', 'Swim', 'Strength', 'Other'}

def compare(review):
    errors, warnings = [], []
    def require(obj, names, path):
        if not isinstance(obj, dict):
            errors.append(path + ' must be an object')
            return False
        okay = True
        for name in names:
            if not isinstance(obj.get(name), str) or not obj[name].strip():
                errors.append(path + '.' + name + ' needs explicit text')
                okay = False
        return okay
    def items(obj, name, path, minimum=0, maximum=60):
        value = obj.get(name)
        if not isinstance(value, list) or not minimum <= len(value) <= maximum:
            errors.append(f'{path}.{name}: expected {minimum}–{maximum} entries')
            return []
        return value
    def explicit_gap(key):
        return isinstance(review.get(key), str) and bool(review[key].strip())
    def id_list(obj, name, path, valid_ids, minimum=0):
        values = items(obj, name, path, minimum)
        if any(not isinstance(x, str) or x not in valid_ids for x in values):
            errors.append(path + '.' + name + ' references unknown IDs')
            return []
        if len(values) != len(set(values)):
            errors.append(path + '.' + name + ' has duplicate IDs')
        return values

    if not isinstance(review, dict):
        raise ValueError('Review must be an object')
    require(review, ('scope','phase','limiter','raceDemand','adaptation','athleteEvidence',
                     'surrounding','constraints','progression'), 'review')
    if review.get('sport') not in SPORTS:
        errors.append('review.sport must be Run, Bike, Swim, Strength or Other')
    if not (type(review.get('baselineVersion')) is int and review['baselineVersion'] >= 1 or
            review.get('baselineVersion') in ('new','unsaved','unknown')):
        errors.append('review.baselineVersion must name the reviewed version or new/unsaved/unknown')
    if review.get('baselineVersion') == 'unknown':
        warnings.append('Baseline version unknown: do not apply to a saved plan.')

    searches = items(review,'sourceSearches','review',1,12)
    families = set()
    for index, entry in enumerate(searches):
        path = f'sourceSearches[{index}]'
        if not require(entry,('family','query','disposition','limitations'),path):
            continue
        families.add(entry['family'].strip().casefold())
    if len(families) < 2 and not explicit_gap('searchGap'):
        errors.append('Compare multiple relevant families or explain the specific search/access gap')
    elif len(families) < 2:
        warnings.append('Limited source-family search; review remains provisional.')

    sources = {}
    for index, entry in enumerate(items(review,'sources','review',0,60)):
        path = f'sources[{index}]'
        if not require(entry,('id','title','author','year','kind','access','url','locator',
                              'readDepth','summary','limitations'),path):
            continue
        sid = entry['id']
        if sid in sources:
            errors.append(path + '.id duplicated')
            continue
        if entry['kind'] not in ('plan','research','method','collection','athlete'):
            errors.append(path + '.kind invalid')
        if entry['access'] not in ACCESS:
            errors.append(path + '.access invalid')
        if entry['kind'] == 'plan':
            require(entry,('originalPrescription','neighboringProgression'),path)
        if entry['kind'] == 'research':
            require(entry,('population','finding','transferLimit'),path)
        if 'physicalPage' in entry and (type(entry['physicalPage']) is not int or entry['physicalPage'] < 1):
            errors.append(path + '.physicalPage must be one-based')
        if entry['access'] in ('indexed','restricted','unavailable'):
            warnings.append(sid + ': unavailable content is a search gap, not supporting evidence.')
        if entry['access'] in ('partial','abstract'):
            warnings.append(sid + ': limited evidence; do not infer unseen content or full methods.')
        sources[sid] = entry

    options = {}
    metrics = {}
    modes = set()
    for index, option in enumerate(items(review,'options','review',2,12)):
        path = f'options[{index}]'
        if not require(option,('id','mode','application','adaptation','why','tradeoff','phaseFit',
                               'adjacentFit','timeBasis'),path):
            continue
        oid = option['id']
        if oid in options:
            errors.append(path + '.id duplicated')
            continue
        mode = option['mode']
        if mode not in MODES:
            errors.append(path + '.mode must be keep/adopt/adapt/replace')
        modes.add(mode)
        refs = id_list(option,'sourceIds',path,sources)
        science = id_list(option,'scienceIds',path,sources)
        read = [sources[x] for x in refs if sources[x]['access'] in ('full','partial')]
        if mode in ('adopt','adapt') and not any(x['kind'] in ('plan','collection') for x in read):
            errors.append(path + ' requires a read original plan or workout collection')
        if mode == 'replace' and not read and not explicit_gap('searchGap'):
            errors.append(path + ' requires read supporting sources or a specific search gap')
        science = [sources[x] for x in science]
        if any(x['kind']!='research' or x['access'] not in RESEARCH_DEPTH for x in science):
            errors.append(path + '.scienceIds must identify read research, not plan titles or uninspected papers')
        if mode != 'keep' and not science and not explicit_gap('researchGap'):
            errors.append(path + ' needs research support or an explicit research gap')
        if mode != 'keep':
            require(option,('scienceBridge','transferLimit'),path)
        if any(sources[x]['access'] in ('indexed','restricted','unavailable') for x in refs):
            errors.append(path + '.sourceIds includes uninspected content; record it as a gap instead')
        if option['timeBasis'] not in ('exact','estimated'):
            errors.append(path + '.timeBasis must be exact or estimated (not measured execution)')
        if option['timeBasis'] == 'estimated':
            require(option,('estimateBasis',),path)
        options[oid] = option
        try:
            raw = option.get('workout')
            if not isinstance(raw, dict) or raw.get('sport') != review.get('sport'):
                raise ValueError('workout sport must match review sport')
            steps = expand_steps(raw.get('steps'),review.get('sport'))
            if not steps:
                raise ValueError('complete workout steps required')
            if any(s.get('role') not in ROLES for s in steps):
                raise ValueError('every step needs an explicit role (warmup/work/recovery/easy/cooldown/technique/other)')
            if any(not isinstance(s.get('target'),str) or not s['target'].strip()
                   for s in steps if s['role']=='work'):
                raise ValueError('work steps require an intensity target or effort cue')
            if 'optionalSteps' in raw:
                raise ValueError('compare each complete base/extended option separately')
            minutes = option.get('minutes')
            if type(minutes) not in (int,float) or not isfinite(minutes) or minutes <= 0:
                raise ValueError('minutes must be a positive session duration')
            total = sum(s['time'] for s in steps)
            if not isfinite(total):
                raise ValueError('total duration must be finite')
            if abs(minutes-total) > 0.01:
                raise ValueError(f'prescribed {minutes:g} minutes but steps add to {total:g}')
            work = [s for s in steps if s['role']=='work']
            recover = [s for s in steps if s['role']=='recovery']
            w, r = sum(s['time'] for s in work), sum(s['time'] for s in recover)
            distances = {}
            for s in steps:
                if 'distance' in s:
                    unit = s['unit']
                    bucket = distances.setdefault(unit,dict(knownTotal=0,knownWork=0,stepsWithDistance=0))
                    bucket['knownTotal'] += s['distance']
                    bucket['knownWork'] += s['distance'] if s['role']=='work' else 0
                    bucket['stepsWithDistance'] += 1
            if any(not isfinite(v) for bucket in distances.values() for v in bucket.values()):
                raise ValueError('distance totals must be finite')
            metrics[oid] = dict(totalMinutes=round(total,4),workMinutes=round(w,4),
                                recoveryMinutes=round(r,4),workRepCount=len(work),
                                longestWorkRepMinutes=round(max((s['time'] for s in work),default=0),4),
                                workDensity=round(w/(w+r),4) if w+r else None,
                                workTargets=list(dict.fromkeys(s['target'] for s in work)),
                                timeBasis=option['timeBasis'],distancesByUnit=distances,
                                distanceCoverage='known distances only; unspecified distances are not zero')
            # Same quality minutes do not imply same load, intensity or metabolic cost.
        except (ValueError,TypeError,KeyError,AttributeError,OverflowError) as exc:
            errors.append(path + ': ' + str(exc))
    keep = [a['id'] for a in options.values() if a['mode']=='keep']
    if len(keep) != 1 or len(modes) < 2:
        errors.append('Compare exactly one keep-current option with at least one different intervention')
    require(review,('selectedId','whyPreferred','whyNotStrongest','conditions','fallback'), 'review')
    selected = review.get('selectedId')
    if not isinstance(selected,str) or selected not in options:
        errors.append('selectedId must identify the proposed option, including keep if preferred')
        selected = None
    if selected and options[selected]['mode'] != 'keep' and explicit_gap('researchGap') and not options[selected].get('scienceIds'):
        warnings.append('Selected option lacks verified research: rationale is provisional, not evidence-validated.')
    feedback = review.get('feedback')
    if require(feedback,('reviewWhen','adjustIf','nextAction'), 'feedback'):
        for index, metric in enumerate(items(feedback,'metrics','feedback',1,12)):
            require(metric,('metric','baseline','successCriterion','comparableConditions'),f'feedback.metrics[{index}]')
    if explicit_gap('searchGap'):
        warnings.append('Search gap disclosed; breadth not independently verified.')
    if explicit_gap('researchGap'):
        warnings.append('Research gap disclosed; do not claim missing evidence supports the recommendation.')
    delta = {}
    if selected in metrics and len(keep)==1 and keep[0] in metrics:
        for k in ('totalMinutes','workMinutes','recoveryMinutes','workRepCount','longestWorkRepMinutes','workDensity'):
            a,b=metrics[selected][k],metrics[keep[0]][k]
            delta[k]=round(a-b,4) if a is not None and b is not None else None
    return dict(passed=not errors,errors=errors,warnings=warnings,
                options=metrics,selectedId=selected,selectedVersusKeep=delta,
                reviewOnly=True,notApproval=True,
                note='Receipt completeness and arithmetic only. Source claims, athlete fit, physiological cost, safety and coaching quality require original inspection and judgment. No plan, database or decision is written.')

