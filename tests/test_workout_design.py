"""Synthetic source-to-prescription receipt/retrieval tests; not athlete advice."""
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
import hashlib
import json
import os
import subprocess
import sys
import unittest

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'server'))
from server import App, TOOLS
from workout_design import compare
from test_integration import fixture

def step(role,time,target='Easy',**kwargs):
    return dict(role=role,label=role,time=time,target=target,**kwargs)

def repeats(work_times,rests,target='controlled threshold'):
    result=[step('warmup',12)]
    for i,w in enumerate(work_times):
        result.append(step('work',w,target))
        if i<len(rests):result.append(step('recovery',rests[i]))
    result.append(step('cooldown',60-sum(s['time'] for s in result)))
    return result

def source_fixture():
    return [
        dict(id='P1',title='Synthetic interval schedule',author='Test A',year='2026',
             kind='plan',access='full',url='https://example.invalid/plan',
             locator='physical page 2, week 2 Tuesday',physicalPage=2,readDepth='synthetic original',
             summary='4x6 minutes; short recoveries',limitations='synthetic fixture',
             originalPrescription='4 x 6 minutes controlled, 2-minute recoveries',
             neighboringProgression='Week 1 shorter; week 3 sustained work'),
        dict(id='P2',title='Synthetic sustained schedule',author='Test B',year='2026',
             kind='plan',access='partial',url='https://example.invalid/alternate',
             locator='physical page 1, week 3 Friday',physicalPage=1,readDepth='synthetic available excerpt',
             summary='2x12 minutes; longer recovery',limitations='Synthetic available week only',
             originalPrescription='2 x 12 minutes controlled, 3 minutes between',
             neighboringProgression='Adjacent weeks not available'),
        dict(id='R1',title='Synthetic study',author='Test C',year='2026',
             kind='research',access='full',url='https://example.invalid/study',
             locator='section results, physical page 3',physicalPage=3,readDepth='synthetic full text',
             summary='A hypothetical result supports repeatability',limitations='synthetic no evidence',
             population='Synthetic comparison',finding='Hypothetical finding only',
             transferLimit='No proof of exact dose')
    ]

def candidate(id,mode,sport,steps,source_ids):
    out=dict(id=id,mode=mode,application='synthetic normalized prescription comparison',
             adaptation='hypothetical objective',why='fixture choice',tradeoff='fixture trade-off',
             phaseFit='fixture phase',adjacentFit='fixture adjacent sessions',timeBasis='exact',
             sourceIds=source_ids,scienceIds=['R1'],scienceBridge='Fixture principle only',
             transferLimit='No real athlete inference',
             minutes=sum(s['time'] for s in steps),workout=dict(sport=sport,steps=steps))
    return out

def receipt(sport='Run'):
    return dict(sport=sport,baselineVersion=1,scope='synthetic key session',phase='build',
                limiter='synthetic limiter',raceDemand='synthetic race need',adaptation='repeatable controlled effort',
                athleteEvidence='synthetic only; no athlete data',surrounding='previous and next fixture sessions',
                constraints='synthetic 60-minute availability',progression='sustained work before later progression',
                sourceSearches=[dict(family='short repetitions',query='fixture A',disposition='found',
                                     limitations='synthetic'),
                                dict(family='long repetitions',query='fixture B',disposition='found',
                                     limitations='synthetic')],
                sources=source_fixture(),
                options=[candidate('existing','keep',sport,repeats([6]*4,[2]*3),['P1']),
                         candidate('long','adapt',sport,repeats([12]*2,[3]),['P2'])],
                selectedId='long',whyPreferred='Longest uninterrupted fixture repetition',
                whyNotStrongest='Short repetitions allow resets; not preferred for fixture stimulus',
                conditions='only if preceding sessions and recovery are normal',fallback='existing lower-density session',
                feedback=dict(reviewWhen='next similar session and following day',adjustIf='poor execution or fatigue',
                              nextAction='repeat, reduce or progress by observed response',metrics=[
                                  dict(metric='rep execution',baseline='unknown until measured',
                                       successCriterion='consistent controlled effort',
                                       comparableConditions='same terrain and surrounding load')]))

class WorkoutDesignTest(unittest.TestCase):
    def test_threshold_comparison(self):
        result=compare(receipt())
        self.assertTrue(result['passed'], result)
        self.assertTrue(result['reviewOnly'] and result['notApproval'])
        self.assertEqual(result['options']['existing']['workMinutes'],24)
        self.assertEqual(result['options']['existing']['recoveryMinutes'],6)
        self.assertEqual(result['options']['existing']['workDensity'],.8)
        self.assertEqual(result['options']['long']['workMinutes'],24)
        self.assertEqual(result['options']['long']['recoveryMinutes'],3)
        self.assertEqual(result['options']['long']['workDensity'],.8889)
        self.assertEqual(result['selectedVersusKeep']['longestWorkRepMinutes'],6)
        self.assertEqual(result['selectedVersusKeep']['totalMinutes'],0)
    def test_long_run_keep_selected_and_not_zone(self):
        r=receipt()
        r['options']=[candidate('easy','keep','Run',[step('easy',90)],['P1']),
                      candidate('finish','adapt','Run',[step('easy',70),step('work',10,'steady, not threshold'),step('cooldown',10)],['P2'])]
        r['selectedId']='easy'
        result=compare(r)
        self.assertTrue(result['passed'],result)
        self.assertEqual(result['options']['easy']['workMinutes'],0)
        self.assertIsNone(result['options']['easy']['workDensity'])
        self.assertEqual(result['options']['finish']['workMinutes'],10)
    def test_5k_time_estimate_and_distance(self):
        r=receipt()
        opt=r['options'][1]
        opt.update(minutes=50,timeBasis='estimated',estimateBasis='20 min synthetic scheduling estimate, not prediction')
        opt['workout']['steps']=[step('warmup',15),step('work',20,'measured 5K benchmark, not threshold',distance=5,unit='km'),step('cooldown',15)]
        result=compare(r)
        self.assertTrue(result['passed'],result)
        self.assertEqual(result['options']['long']['distancesByUnit']['km']['knownWork'],5)
        self.assertEqual(result['options']['long']['timeBasis'],'estimated')
    def test_swim_sendoff_and_exact_yards(self):
        r=receipt('Swim')
        r['options'][0]=candidate('existing','keep','Swim',[step('warmup',10,distance=400,unit='yd'),
            step('work',6,'controlled effort',distance=300,unit='yd'),step('recovery',1),
            step('work',6,'controlled effort',distance=300,unit='yd'),step('cooldown',5,distance=200,unit='yd')],['P1'])
        r['options'][1]=candidate('long','adapt','Swim',[step('warmup',10,distance=400,unit='yd'),
            step('work',12,'controlled sustained effort',distance=600,unit='yd'),
            step('cooldown',5,distance=200,unit='yd')],['P2'])
        for opt in r['options']:
            opt.update(timeBasis='estimated',estimateBasis='synthetic pace and planned rests')
        result=compare(r)
        self.assertTrue(result['passed'],result)
        for opt in ('existing','long'):
            self.assertEqual(result['options'][opt]['distancesByUnit']['yd']['knownTotal'],1200)
            self.assertEqual(result['options'][opt]['distancesByUnit']['yd']['knownWork'],600)
        self.assertEqual(result['selectedVersusKeep']['longestWorkRepMinutes'],6)
    def test_bike_short_repetition_repeat_structure(self):
        r=receipt('Bike')
        opt=r['options'][1]
        opt.update(minutes=60)
        opt['workout']['steps']=[step('warmup',12),dict(repeat=8,steps=[
            step('work',.5,'controlled hard effort'),step('recovery',.25)]),
            step('work',.5,'controlled hard effort'),step('easy',35.5),step('cooldown',6)]
        result=compare(r)
        self.assertTrue(result['passed'],result)
        self.assertEqual(result['options']['long']['workRepCount'],9)
        self.assertEqual(result['options']['long']['recoveryMinutes'],2)
        self.assertEqual(result['options']['long']['workMinutes'],4.5)
    def test_arithmetic_original_and_research_guard(self):
        r=receipt()
        r['options'][1]['minutes']=55
        r['options'][1]['sourceIds']=['R1']
        r['options'][1]['scienceIds']=['P2']
        result=compare(r)
        self.assertFalse(result['passed'])
        joined=' '.join(result['errors'])
        self.assertIn('steps add to',joined)
        self.assertIn('original plan or workout collection',joined)
        self.assertIn('read research',joined)
    def test_unsupported_claim_and_missing_evidence(self):
        r=receipt()
        r['sources'][1]['access']='indexed'
        r['sources'][2]['access']='restricted'
        result=compare(r)
        self.assertFalse(result['passed'])
        self.assertTrue(any('uninspected' in x for x in result['errors']))
        self.assertTrue(any('unavailable content' in x for x in result['warnings']))
    def test_limited_search_is_disclosed(self):
        r=receipt()
        r['sourceSearches']=r['sourceSearches'][:1]
        r['options'][1]['scienceIds']=[]
        r['searchGap']='Second independent family inaccessible'
        r['researchGap']='Original paper unavailable for chosen intervention'
        result=compare(r)
        self.assertTrue(result['passed'],result)
        self.assertTrue(any('provisional' in w for w in result['warnings']))
    def test_missing_metrics_or_wrong_sport_fails(self):
        r=receipt()
        r['feedback']['metrics']=[]
        r['options'][1]['workout']['sport']='Bike'
        result=compare(r)
        self.assertFalse(result['passed'])
        self.assertTrue(any('feedback.metrics' in e for e in result['errors']))
        self.assertTrue(any('workout sport' in e for e in result['errors']))
    def test_work_targets_and_no_automatic_option_extension(self):
        r=receipt()
        r['options'][1]['workout']['steps'][1].pop('target')
        self.assertFalse(compare(r)['passed'])
        r=receipt();r['options'][1]['workout']['optionalSteps']=[]
        self.assertFalse(compare(r)['passed'])
    def test_mcp_tool_and_no_athlete_write(self):
        with TemporaryDirectory() as root:
            app=App(root)
            aid=app.store.create('Synthetic test','America/Los_Angeles')['id']
            draft=app.store.draft(aid,fixture(aid),None)
            app.store.activate(aid,draft['version'],None)
            before=hashlib.sha256(app.store.path.read_bytes()).hexdigest()
            try:
                result=app.call('forge226_workout_design_review',{'review':receipt()})
                self.assertTrue(result['passed'],result)
                self.assertEqual(app.store.active_version(aid),draft['version'])
                self.assertEqual(hashlib.sha256(app.store.path.read_bytes()).hexdigest(),before)
            finally:
                app.garmin.close();app.strava.close()
            env={**os.environ,'FORGE226_DATA_DIR':root,'PYTHONDONTWRITEBYTECODE':'1'}
            messages=[dict(jsonrpc='2.0',id=1,method='initialize',params={'protocolVersion':'2025-06-18'}),
                      dict(jsonrpc='2.0',id=2,method='tools/list'),
                      dict(jsonrpc='2.0',id=3,method='tools/call',
                           params={'name':'forge226_workout_design_review','arguments':{'review':receipt()}})]
            process=subprocess.run(['sh',str(ROOT/'bin/launch')],input=''.join(json.dumps(m)+'\n' for m in messages),
                                   env=env,text=True,capture_output=True,timeout=20,check=True)
            rows=[json.loads(line)['result'] for line in process.stdout.splitlines()]
            self.assertEqual(rows[0]['serverInfo']['version'],'0.15.1')
            names={x['name'] for x in rows[1]['tools']}
            self.assertTrue({'forge226_workout_design_review','forge226_knowledge_candidates'}<=names)
            self.assertFalse(rows[2]['isError'])
            self.assertTrue(rows[2]['structuredContent']['passed'])
            self.assertEqual(hashlib.sha256(app.store.path.read_bytes()).hexdigest(),before)

