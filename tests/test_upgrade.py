import subprocess, sys
import json
import tempfile
import unittest
from datetime import date
from pathlib import Path
from test_coaching import App, coached, row
from coach_review import compare_laps, report
from tracker_import import backup, restore


class Upgrade(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.app=App(self.temp.name)
        self.addCleanup(self.app.garmin.close)
        self.addCleanup(self.app.strava.close)
        self.store=self.app.store
        self.a=self.store.create('Synthetic','America/Los_Angeles')['id']
        self.state=coached(self.a)

    def call(self,name,**kw):
        return self.app.call('forge226_'+name,dict(athlete_id=self.a,**kw))

    def test_registry(self):
        f=self.store.root/'coaching-sources.json'
        f.write_text(json.dumps({self.a:[dict(topic='audit',title='Library',url='https://docs.google.com/document/d/example/edit',verifiedOn='2020-01-01',summary='cached')]}))
        c=self.call('coaching_context',topic='run')
        self.assertTrue(c['sources'][0]['reviewDue'])
        f.write_text(f.read_text().replace('docs.google.com','docs.google.com.invalid'))
        self.assertTrue(self.call('get_context')['coaching']['registryWarning'])
        self.assertFalse(self.call('coaching_context')['sources'])

    def test_decisions(self):
        item=dict(topic='bike',source='test',decision='repeat',why='limited data',evidence='two weeks',
                  expected='consistent',reviewOn='2020-01-01',version=None,confirmed=False)
        with self.assertRaises(ValueError): self.call('record_decision',item=item)
        item.update(confirmed=True)
        old=self.call('record_decision',item=item)
        new=self.call('record_decision',item=dict(item,supersedes=old['id'],outcome='completed'))
        with self.assertRaises(ValueError): self.call('record_decision',item=dict(item,supersedes=old['id']))
        c=self.call('get_context')['coaching']['decisions']
        self.assertEqual([v['id'] for v in c],[new['id']])
        self.assertTrue(c[0]['due'])
        self.a=self.store.create('Other','UTC')['id']
        self.assertFalse(self.call('coaching_context')['decisions'])

    def test_travel(self):
        t=dict(start='2026-11-08T16:00:00-05:00',end='2026-11-09T00:59:00-08:00',
               arrivalZone='America/Los_Angeles',confirmed=True)
        self.state['travelWindows']=[t]
        self.state['sessions'][0]['startsAt']='2026-11-09T07:00:00-08:00'
        def review(): return self.call('review_candidate',state=self.state)
        self.assertIn('overnight',str(review()['coachingWarnings']))
        t['end']='2026-11-09T08:00:00-08:00'
        self.assertFalse(review()['passed'])
        t['confirmed']=False
        self.assertTrue(review()['passed'])
        self.assertIsNone(self.store.active_version(self.a))

    def test_distance(self):
        s=self.state['sessions'][0]
        s.update(sport='Swim',swimTotal=dict(unit='yd',distance=1000),
                 profileSteps=[dict(label='set',time=45,distance=1000,unit='m')])
        self.assertIn('swim distance',str(self.call('review_candidate',state=self.state)['errors']))

    def test_fit_selection(self):
        d={'laps':[dict(durationSeconds=n,averagePower=p) for n,p in [(60,200),(30,70),(120,230)]]}
        self.assertEqual(compare_laps(d,[1,3],'averagePower')['weightedMean'],220)
        self.assertFalse(compare_laps(d,[1,3],'averageHr')['available'])
        with self.assertRaises(ValueError): compare_laps(d,[1,1],'averagePower')

    def test_missing(self):
        d=report(self.state,[row(1,'2026-11-09')],[],{},date(2026,11,15))
        self.assertEqual(d['weeks'][-1]['sports']['Bike'],dict(planned=135,logged=60))
        self.assertFalse(d['activities'][0]['decoded'])
        self.assertFalse(d['wellness'])
        self.assertEqual(len(self.call('coaching_report')['weeks']),8)

    def test_24_versions_backup(self):
        previous=None
        for version in range(1,25):
            if previous:
                self.state['reviewDecisions']=[dict(date='2026-11-10',action='reschedule',evidence='Synthetic data',reason='Travel change',changes='Revalidate week',nextReviewDate='2026-11-17')]
            draft=self.call('save_plan_draft',state=self.state,parent_version=previous)
            args=dict(version=version,expected_active=previous)
            with self.assertRaises(ValueError): self.call('activate_plan',**args)
            with self.assertRaises(ValueError): self.call('activate_plan',approved_version=version+1,**args)
            self.call('activate_plan',approved_version=version,**args)
            previous=version
        run = subprocess.run([sys.executable, "-B", str(Path(__file__).resolve().parents[1]/"bin/preflight.py"), str(self.store.path)], capture_output=True, text=True, check=True)
        receipt = json.loads(run.stdout)
        self.assertEqual((receipt["activeVersion"], receipt["versions"]), (24, 24))
        dest=self.store.root/'isolated'
        restore(backup(self.store)['path'],dest)
        other=App(dest)
        self.addCleanup(other.garmin.close)
        self.addCleanup(other.strava.close)
        self.assertEqual(other.store.active_version(self.a),24)
        for i in range(1,25):
            self.assertEqual(other.store.plan(self.a,i),self.store.plan(self.a,i))
        self.assertEqual(self.call('tracking_review',week='2026-11-09')['development']['version'],24)
