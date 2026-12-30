"""Read-only design comparison. Validates supplied evidence receipts and dose arithmetic,
not the truth of a citation, applicability of a study, or physiological safety.
"""
from math import isfinite
from urllib.parse import urlsplit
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
    def documented_gap(key):
        return explicit_gap(key) and review[key].strip().casefold() not in ('none','n/a','na','unknown','not applicable')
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
                     'surrounding','constraints','progression','targetModality'), 'review')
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

    # Specific original-plan discovery is separate from generic research/collection
    # searches. A collection entry, inaccessible title, alias or repeated edition
    # does not substitute for an inspected independent original.
    read_plan_ids = set()
    plan_families = set()
    for index, search in enumerate(items(review,'planSearches','review',1,12)):
        path = f'planSearches[{index}]'
        if not require(search,('family','query','disposition','limitations'),path):
            continue
        plan_families.add(search['family'].strip().casefold())
        for sid in id_list(search,'sourceIds',path,sources):
            source = sources[sid]
            if source['kind']!='plan' or source['access'] not in ('full','partial'):
                errors.append(path + '.sourceIds must identify inspected original plans, not collections or uninspected leads')
            else:
                read_plan_ids.add(sid)
    identities, links, distinct, authors = set(),set(),[],set()
    for sid in sorted(read_plan_ids):
        source=sources[sid]
        identity=(source['author'].strip().casefold(),source['title'].strip().casefold())
        raw=source['url'].strip()
        try:
            url=urlsplit(raw)
            link=(url.netloc.casefold(),url.path.rstrip('/')) if url.netloc else None
        except ValueError:
            errors.append('Invalid original plan URL: '+sid)
            link=None
        if identity in identities or (link and link in links):
            continue
        identities.add(identity)
        if link:
            links.add(link)
        distinct.append(sid)
        authors.add(identity[0])
    if len(distinct)<2 and not documented_gap('planSearchGap'):
        errors.append('Compare multiple independently identified, inspected original plans for this target modality, or document the specific search/no-match/access gap')
    elif len(distinct)<2:
        warnings.append('Fewer than two original plan candidates; modality-specific applicability remains provisional, not a completeness claim.')
    if len(distinct)>=2 and len(authors)<2:
        warnings.append('Original plan candidates share an author; explain their independence and seek other relevant authors where available.')
    if documented_gap('planSearchGap'):
        warnings.append('Original-plan discovery limitations disclosed; search breadth is not independently verified.')
    plan_discovery=dict(targetModality=review.get('targetModality'),searchFamilies=len(plan_families),
                        inspectedOriginalPlanIds=sorted(read_plan_ids),
                        distinctOriginalPlanIds=distinct,gapDisclosed=documented_gap('planSearchGap'))

    options = {}
    metrics = {}
    step_sequences = {}
    option_source_refs = {}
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
        option_source_refs[oid]=refs
        science = id_list(option,'scienceIds',path,sources)
        read = [sources[x] for x in refs if sources[x]['access'] in ('full','partial')]
        if mode != 'keep' and any(x['kind']=='plan' and x['id'] not in read_plan_ids for x in read):
            errors.append(path + ' cites an original plan not recorded in the modality-specific plan searches')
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
                    bucket = distances.setdefault(unit,dict(knownTotal=0,knownWork=0,stepsWithDistance=0,workStepsWithDistance=0))
                    bucket['knownTotal'] += s['distance']
                    bucket['knownWork'] += s['distance'] if s['role']=='work' else 0
                    bucket['stepsWithDistance'] += 1
                    bucket['workStepsWithDistance'] += int(s['role']=='work')
            if any(not isfinite(v) for bucket in distances.values() for v in bucket.values()):
                raise ValueError('distance totals must be finite')
            # Keep only dose/role/target data for comparison. Relabeling the
            # same prescription does not constitute a different intervention.
            step_sequences[oid] = [(s['role'],s['time'],s.get('target'),s.get('distance'),s.get('unit')) for s in steps]
            metrics[oid] = dict(totalMinutes=round(total,4),workMinutes=round(w,4),stepCount=len(steps),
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
    # Compare an actual alternate with the same relevant prescribed dose:
    # work minutes/distance for intervals; whole endurance minutes/distance
    # where no main work is marked. Equal numbers do not establish equal load.
    dose_comparison = {'status':'missing','gapDisclosed':documented_gap('doseMatchGap')}
    match=review.get('doseMatch')
    if match is None:
        if not documented_gap('doseMatchGap'):
            errors.append('Compare a dose-matched alternate to keep, or document why no credible comparable alternate fits')
        else:
            dose_comparison['status']='gap'
            warnings.append('Dose-matched comparison unavailable: do not claim dose-matched superiority.')
    elif require(match,('alternativeId','metric','whyComparable','structureChange'),'doseMatch'):
        alt=match['alternativeId']; metric=match['metric']
        if len(keep)!=1 or keep[0] not in metrics or alt not in metrics or alt==keep[0]:
            errors.append('doseMatch.alternativeId must identify a complete non-keep option compared with keep')
        elif metric not in ('workMinutes','workDistance','totalMinutes','totalDistance'):
            errors.append('doseMatch.metric must be workMinutes/workDistance/totalMinutes/totalDistance')
        else:
            k=keep[0];a,b=metrics[k],metrics[alt]
            if a['workMinutes']>0 and metric not in ('workMinutes','workDistance'):
                errors.append('Dose-match main-set work for a prescribed work-based session, not only total session duration')
            if step_sequences[k]==step_sequences[alt]:
                errors.append('Dose-matched alternate must change actual structure or intensity, not only a label')
            if read_plan_ids and not (set(option_source_refs.get(alt,[])) & read_plan_ids):
                if documented_gap('planSearchGap'):
                    warnings.append('Original-plan transfer gap disclosed; dose-matched alternate is not directly sourced to an inspected original plan.')
                else:
                    errors.append('Dose-matched alternate must connect to an inspected original plan when relevant originals are available')
            x=y=None
            if metric in ('workMinutes','totalMinutes'):
                x,y=a[metric],b[metric]
            else:
                unit=match.get('unit')
                if unit not in ('yd','m','km','mi'):
                    errors.append('doseMatch.unit is required for a distance comparison (yd/m/km/mi)')
                else:
                    key,n=('knownWork','workStepsWithDistance') if metric=='workDistance' else ('knownTotal','stepsWithDistance')
                    count='workRepCount' if metric=='workDistance' else 'stepCount'
                    da,db=a['distancesByUnit'].get(unit,{}),b['distancesByUnit'].get(unit,{})
                    if (da.get(n)!=a[count] or db.get(n)!=b[count] or
                        not da.get(key,0)>0 or not db.get(key,0)>0):
                        errors.append('Distance dose-match requires explicit complete same-unit distances; do not infer unknown distance as zero')
                    else:
                        x,y=da[key],db[key]
            if x is not None and y is not None:
                if metric=='workMinutes' and (x<=0 or y<=0):
                    errors.append('Work-minute dose-match requires positive main-set work; choose endurance total if no work is prescribed')
                same=abs(x-y)<=0.01 and x>0 and y>0
                if not same:
                    errors.append('Claimed dose match fails arithmetic: keep and alternate must have the same relevant positive prescribed dose')
                if set(a['workTargets'])!=set(b['workTargets']):
                    warnings.append('Main-set target labels differ: matching prescribed quantity does not establish same intensity or physiological load.')
                dose_comparison=dict(status='matched' if same else 'unmatched',alternativeId=alt,
                                     metric=metric,unit=match.get('unit') if 'Distance' in metric else 'min',
                                     keep=round(x,4),alternate=round(y,4),delta=round(y-x,4),
                                     timeBasis={'keep':a['timeBasis'],'alternate':b['timeBasis']},
                                     workTargetLabelsMatch=set(a['workTargets'])==set(b['workTargets']),
                                     gapDisclosed=documented_gap('doseMatchGap'))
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
                planDiscovery=plan_discovery,doseMatchedComparison=dose_comparison,
                reviewOnly=True,notApproval=True,
                note='Receipt completeness and arithmetic only. Source claims, athlete fit, physiological cost, safety and coaching quality require original inspection and judgment. No plan, database or decision is written.')

