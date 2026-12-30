"""Unit/integration/MCP tests use original synthetic text, no private sources."""
import csv
import hashlib
import importlib.util
import json
import os
import shutil
import sqlite3
import stat
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'server'))
from knowledge_library import Library, CATALOG_NAME, CACHE_NAME, FIELDS
from server import App
from test_integration import fixture


def make_pdf(path, texts):
    path.parent.mkdir(parents=True, exist_ok=True)
    objects = ['<< /Type /Catalog /Pages 2 0 R >>', '',
               '<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>']
    kids = []
    for content in texts:
        n = len(objects)+1
        kids.append(f'{n} 0 R')
        objects.append(f'<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Resources << /Font << /F1 3 0 R >> >> /Contents {n+1} 0 R >>')
        text = content.replace('\\', r'\\').replace('(', r'\(').replace(')',r'\)')
        stream = f'BT /F1 12 Tf 35 740 Td ({text}) Tj ET'
        objects.append(f'<< /Length {len(stream.encode())} >>\nstream\n{stream}\nendstream')
    objects[1] = f'<< /Type /Pages /Count {len(kids)} /Kids [{" ".join(kids)}] >>'
    data = b'%PDF-1.4\n'
    offsets = [0]
    for i, obj in enumerate(objects,1):
        offsets.append(len(data))
        data += f'{i} 0 obj\n{obj}\nendobj\n'.encode('ascii')
    xref = len(data)
    data += f'xref\n0 {len(offsets)}\n0000000000 65535 f \n'.encode()
    data += b''.join(f'{o:010d} 00000 n \n'.encode() for o in offsets[1:])
    data += f'trailer\n<< /Size {len(offsets)} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n'.encode()
    path.write_bytes(data)


def fake_extract(path):
    return path.read_text().split('\f')


class LibraryTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.base = Path(self.tmp.name)
        self.data = self.base/'private'
        self.data.mkdir()
        self.root = self.base/'library'
        self.root.mkdir()
        (self.data/'knowledge-library.json').write_text(json.dumps({'root':str(self.root)}))
        self.lib = Library(self.data, fake_extract)
    def tearDown(self):
        self.tmp.cleanup()
    def file(self, relative, content):
        p = self.root/relative
        p.parent.mkdir(parents=True,exist_ok=True)
        p.write_text(content)
        return p
    def manifest(self, rows):
        p = self.root/'14 - Training Plan Examples'/CATALOG_NAME
        p.parent.mkdir(exist_ok=True)
        with p.open('w',newline='') as f:
            writer = csv.DictWriter(f,fieldnames=FIELDS)
            writer.writeheader()
            writer.writerows(rows)
    def test_discovery_incremental_and_removal(self):
        p = self.file('03 - Cycling/Plan.pdf', 'Week 1 easy\fWeek 2 threshold 3 x 8 minutes')
        x = self.lib.sync()
        self.assertEqual((x['indexed'],x['reindexed']), (1,1))
        self.assertEqual(self.lib.sync()['reindexed'],0)
        a = self.lib.search('threshold',week=2)['matches'][0]
        self.assertEqual(a['physicalPage'],2)
        self.assertEqual(a['source']['status'],'Pending Verification')
        self.file('03 - Cycling/New.pdf','Week 5 threshold')
        self.assertEqual(self.lib.search('threshold')['totalMatches'],2)
        p.write_text('Week 2 changed intervals')
        self.assertEqual(self.lib.search('intervals')['totalMatches'],1)
        p.unlink()
        self.assertEqual(self.lib.search('intervals')['totalMatches'],0)
    def test_multi_family_candidates_diversify_and_refresh_once(self):
        self.file('04 - Running/A.pdf','Week 1 threshold threshold threshold\fWeek 2 threshold threshold\fWeek 3 threshold')
        self.file('04 - Running/B.pdf','Week 5 threshold continuous')
        self.file('13 - Original Research Library/04 - Running/C.pdf','Research recovery')
        request={'families':[{'family':'threshold','queries':[{'query':'threshold','discipline':'run'}]},
                             {'family':'research','queries':[{'query':'recovery','kind':'research'}]}],
                 'limitPerFamily':2}
        with patch.object(self.lib,'sync',wraps=self.lib.sync) as sync:
            result=self.lib.candidates(request)
            self.assertEqual(sync.call_count,1)
        family=result['families'][0]
        self.assertEqual(family['totalDistinctPages'],4)
        self.assertEqual(family['distinctSources'],2)
        self.assertEqual(len({x['source']['id'] for x in family['matches']}),2)
        self.assertTrue(family['truncated'])
        self.assertEqual(result['families'][1]['queries'][0]['totalMatches'],1)
        self.assertEqual(result['families'][1]['matches'][0]['source']['kind'],'research')
        with self.assertRaises(ValueError):self.lib.candidates({'families':[]})

    def test_provenance_hash_and_pages(self):
        rel = '02 - Swimming/Plan.pdf'
        p = self.file(rel,'Week 1 aerobic\fWeek 17 3 x 100')
        h = hashlib.sha256(p.read_bytes()).hexdigest()
        self.manifest([dict(relativePath=rel,title='Swim plan',sourceId='SW1',author='Test',
                            kind='plan',discipline='Swimming',pageCount='2',sha256=h,
                            status='Complete — Original PDF',
                            driveUrl='https://drive.google.com/file/d/example/view')])
        hit = self.lib.search('',source='SW1',week=17)['matches'][0]
        self.assertEqual(hit['physicalPage'],2)
        page = self.lib.page('SW1',2)
        self.assertEqual(page['text'],'Week 17 3 x 100')
        self.assertTrue(page['source']['contentVerifiedAgainstCatalog'])
        p.write_text('Week 1 aerobic\fWeek 17 4 x 100')
        self.assertFalse(self.lib.page('SW1',2)['source']['catalogHashMatches'])
    def test_no_arbitrary_path_or_symlink(self):
        p = self.base/'external.pdf'
        p.write_text('secret')
        (self.root/'link.pdf').symlink_to(p)
        self.assertEqual(self.lib.sync()['documents'],0)
        with self.assertRaises(ValueError):
            self.lib.page(str(p),1)
    def test_blank_failed_and_retry(self):
        self.file('05 - Strength and Mobility/Two.pdf','first\f   ')
        p = self.file('13 - Original Research Library/Bad.pdf','bad')
        def extractor(path):
            if path.resolve() == p.resolve(): raise ValueError('bad file')
            return fake_extract(path)
        x = Library(self.data,extractor).sync()
        self.assertEqual(x['blankTextPages'],1)
        self.assertEqual(x['failureCount'],1)
        x = self.lib.sync()
        self.assertEqual(x['failureCount'],0)
        self.assertEqual(x['reindexed'],1)
    def test_ambiguous_catalog_id(self):
        for n in ('One','Two'):
            self.file(f'04 - Running/{n}.pdf','Week 2 interval')
        self.manifest([dict(relativePath=f'04 - Running/{n}.pdf',sourceId='R1') for n in ('One','Two')])
        with self.assertRaisesRegex(ValueError,'Ambiguous'):
            self.lib.page('R1',1)
    def test_letter_spaced_week_and_numbered_table(self):
        self.file('02 - Swimming/Spaced.pdf','W E E K  1 7  \n 3 x 200\fW E E K  1 8')
        self.file('04 - Running/Table.pdf','Week  Mon  Tue  Wed  Thu  Fri\n 4    Rest   Easy   Tempo')
        self.assertEqual(self.lib.search('',week=17)['totalMatches'],1)
        result = self.lib.search('',week=4)['matches'][0]
        self.assertEqual(result['weekMatchKind'],'candidate-table-row')
    def test_catalog_normalizes_actual_kind_and_granular_discipline(self):
        self.file('03 - Cycling/A.pdf','Week 2 threshold')
        self.file('13 - Original Research Library/03 - Cycling/B.pdf','Threshold study')
        self.manifest([
            dict(relativePath='03 - Cycling/A.pdf',kind='training_plan',discipline='cycling'),
            dict(relativePath='13 - Original Research Library/03 - Cycling/B.pdf',
                 kind='research',discipline='Cycling — durability under prior exercise'),
        ])
        self.assertEqual(self.lib.catalog(discipline='bike',kind='plan')['total'],1)
        self.assertEqual(self.lib.catalog(discipline='cycling',kind='training_plan')['total'],1)
        result = self.lib.search('threshold',discipline='bike',kind='research')['matches'][0]['source']
        self.assertEqual(result['discipline'],'bike')
        self.assertEqual(result['disciplineLabel'],'Cycling — durability under prior exercise')
    def test_duplicate_and_permissions(self):
        for n in ('One','Two'):
            self.file(f'04 - Running/{n}.pdf','Week 2 interval')
        self.assertEqual(self.lib.sync()['duplicateContentGroups'],1)
        self.assertEqual(stat.S_IMODE((self.data/CACHE_NAME).stat().st_mode),0o600)
    def test_filters_and_page_offsets(self):
        self.file('04 - Running/A.pdf','Week 1 run '+('x'*13000))
        self.file('03 - Cycling/B.pdf','Week 1 bike')
        x = self.lib.catalog(discipline='Running')
        self.assertEqual(x['total'],1)
        id = x['documents'][0]['id']
        page = self.lib.page(id,1)
        self.assertEqual(len(page['text']),12000)
        self.assertIsNotNone(page['nextOffset'])
        self.assertIsNone(self.lib.page(id,1,page['nextOffset'])['nextOffset'])
    def test_unconfigured_fallback_and_cache_intact(self):
        self.file('04 - Running/A.pdf','Week 1 run')
        self.lib.sync()
        (self.data/'knowledge-library.json').unlink()
        with patch.dict(os.environ,{'FORGE226_KNOWLEDGE_ROOT':''}):
            x = Library(self.data,fake_extract)
            self.assertFalse(x.status()['configured'])
            self.assertIn('host Drive connector', x.status()['hostFallback'])
            with self.assertRaises(ValueError): x.sync()
        self.assertTrue((self.data/CACHE_NAME).is_file())

@unittest.skipUnless(importlib.util.find_spec('pypdf'), 'Optional PDF parser not installed')
class RealPDFTests(unittest.TestCase):
    setUp = LibraryTests.setUp
    tearDown = LibraryTests.tearDown
    manifest = LibraryTests.manifest
    def test_malformed_pdf_stays_failed(self):
        p = self.root/'03 - Cycling'/'Broken.pdf'
        p.parent.mkdir()
        p.write_bytes(b'Not a PDF')
        x = Library(self.data).sync()
        self.assertEqual(x['failureCount'],1)
        self.assertEqual(x['indexed'],0)

    def test_candidate_plan_alias_broadens_partial_outline_only(self):
        files=[
            ('04 - Running/Plan.pdf','PLAN','plan','Complete — Original PDF'),
            ('04 - Running/Outline.pdf','OUT','training_plan_outline','Partial — outline'),
            ('04 - Running/Collection.pdf','COL','workout_collection','Complete — Original PDF'),
            ('04 - Running/Manual.pdf','MAN','coaching_manual','Complete — Original PDF')]
        rows=[]
        for path,sid,kind,status in files:
            pdf=self.root/path
            make_pdf(pdf,['Week 3 threshold 4 x 5 minutes'])
            rows.append(dict(relativePath=path,sourceId=sid,kind=kind,discipline='running',
                             pageCount='1',sha256=hashlib.sha256(pdf.read_bytes()).hexdigest(),
                             status=status))
        self.manifest(rows)
        app=App(self.data)
        try:
            for alias in ('plan','training_plan'):
                result=app.call('forge226_knowledge_candidates',{'request':{'families':[
                    {'family':'plans','queries':[{'query':'threshold','discipline':'run','kind':alias}]}]}})
                f=result['families'][0]
                self.assertEqual({h['source']['sourceId'] for h in f['matches']},{'PLAN','OUT'})
                self.assertEqual(f['queries'][0]['includedKinds'],['training_plan','training_plan_outline'])
                outline=next(h for h in f['matches'] if h['source']['sourceId']=='OUT')
                self.assertEqual(outline['physicalPage'],1)
                self.assertEqual(outline['source']['kind'],'training_plan_outline')
                self.assertEqual(outline['source']['status'],'Partial — outline')
                self.assertFalse(outline['source']['catalogClaimsComplete'])
                self.assertEqual(app.call('forge226_knowledge_catalog',{'kind':alias})['total'],1)
                exact=app.call('forge226_knowledge_search',{'query':'threshold','kind':alias})
                self.assertEqual({h['source']['sourceId'] for h in exact['matches']},{'PLAN'})
            genre=app.call('forge226_knowledge_candidates',{'request':{'families':[
                {'family':'support','queries':[{'query':'threshold','kind':'workout_collection'},
                                               {'query':'threshold','kind':'coaching_manual'}]}]}})
            self.assertEqual({h['source']['sourceId'] for h in genre['families'][0]['matches']},{'COL','MAN'})
            original=app.call('forge226_knowledge_page',{'source':'OUT','page':1})
            self.assertIn('4 x 5 minutes',original['text'])
            self.assertFalse(original['source']['catalogClaimsComplete'])
        finally:
            app.garmin.close();app.strava.close()

    def test_real_pdf_extraction_and_mcp_e2e(self):
        a = self.root/'03 - Cycling'/'Plan.pdf'
        make_pdf(a,['Week 1 easy','Week 2 3 x 8 minutes at threshold'])
        self.manifest([dict(relativePath='03 - Cycling/Plan.pdf',sourceId='P1',
                            kind='plan',discipline='bike',pageCount='2',
                            sha256=hashlib.sha256(a.read_bytes()).hexdigest())])
        b = self.root/'13 - Original Research Library'/'03 - Cycling'/'Study.pdf'
        make_pdf(b,['Synthetic intervention: threshold cycling 24 participants'])
        app = App(self.data)
        athlete = app.store.create('Synthetic athlete','America/Los_Angeles')['id']
        st = fixture(athlete)
        draft = app.call('forge226_save_plan_draft',{'athlete_id':athlete,'state':st,'parent_version':None})
        app.call('forge226_activate_plan',{'athlete_id':athlete,'version':draft['version'],'approved_version':draft['version'],'expected_active':None})
        before = hashlib.sha256(app.store.path.read_bytes()).hexdigest()
        try:
            result = app.call('forge226_knowledge_search',{'query':'threshold'})
            self.assertEqual(result['totalMatches'],2)
            p = app.call('forge226_knowledge_page',{'source':'P1','page':2})
            self.assertIn('3 x 8 minutes',p['text'])
            self.assertEqual(p['physicalPage'],2)
            self.assertTrue(p['source']['catalogHashMatches'])
            new = self.root/'04 - Running'/'New.pdf'
            make_pdf(new,['Week 5 2 x 8 minutes at threshold'])
            self.assertEqual(app.call('forge226_knowledge_search',{'query':'threshold'})['totalMatches'],3)
            leads=app.call('forge226_knowledge_candidates',{'request':{'families':[
                {'family':'workouts','queries':[{'query':'threshold','kind':'plan'}]},
                {'family':'science','queries':[{'query':'threshold','kind':'research'}]}]}})
            self.assertEqual(leads['families'][0]['matches'][0]['source']['sourceId'],'P1')
            self.assertEqual(leads['families'][1]['distinctSources'],1)
            self.assertEqual(app.store.active_version(athlete),draft['version'])
            self.assertEqual(hashlib.sha256(app.store.path.read_bytes()).hexdigest(),before)
        finally:
            app.garmin.close()
            app.strava.close()
        # Fresh actual MCP stdio process (no mocked App).
        env = {**os.environ,'FORGE226_DATA_DIR':str(self.data),'PYTHONDONTWRITEBYTECODE':'1'}
        messages = [
            {'jsonrpc':'2.0','id':1,'method':'initialize','params':{'protocolVersion':'2025-06-18'}},
            {'jsonrpc':'2.0','id':2,'method':'tools/list'},
            {'jsonrpc':'2.0','id':3,'method':'tools/call','params':{'name':'forge226_knowledge_page','arguments':{'source':'P1','page':2}}},
        ]
        proc = subprocess.run([sys.executable,'-B',str(ROOT/'server/server.py')],
                              input=''.join(json.dumps(m)+'\n' for m in messages),
                              capture_output=True,text=True,env=env,timeout=20,check=True)
        rows = [json.loads(line)['result'] for line in proc.stdout.splitlines()]
        self.assertEqual(rows[0]['serverInfo']['version'],'0.15.1')
        self.assertIn('forge226_knowledge_page',{x['name'] for x in rows[1]['tools']})
        self.assertFalse(rows[2]['isError'])
        self.assertIn('threshold',rows[2]['structuredContent']['text'])

if __name__ == '__main__':
    unittest.main()
