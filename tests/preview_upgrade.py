"""Optional browser smoke test. Isolated fixture, never starts a live athlete."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from playwright.sync_api import sync_playwright
from test_coaching import App, coached

with tempfile.TemporaryDirectory() as temp:
    app=App(temp)
    aid=app.store.create('Synthetic','America/Los_Angeles')['id']
    app.store.draft(aid,coached(aid),None)
    app.store.activate(aid,1,None)
    app.garmin.close()
    app.strava.close()
    with subprocess.Popen([sys.executable,'-B','server/tracker_web.py','--port','0','--no-browser'],
                          env=dict(os.environ,FORGE226_DATA_DIR=temp),stdout=subprocess.PIPE,text=True) as proc:
        try:
            url=proc.stdout.readline().strip()
            with sync_playwright() as pw:
                browser=pw.chromium.launch(executable_path=os.getenv('CHROMIUM','/usr/bin/chromium'))
                page=browser.new_page()
                errors=[]
                page.on('pageerror',lambda e: errors.append(str(e)))
                page.set_default_timeout(5000)
                page.goto(url)
                page.get_by_text('Weekly review',exact=True).first.click()
                for heading in ['Training by sport','Recovery context','Coaching decisions','Season checkpoints']:
                    page.get_by_text(heading,exact=True).first.wait_for()
                page.set_viewport_size({'width':390,'height':844})
                assert page.evaluate('document.body.scrollWidth <= window.innerWidth')
                assert not errors,errors
                browser.close()
                print('Synthetic weekly review and narrow layout passed')
        finally:
            proc.terminate()
