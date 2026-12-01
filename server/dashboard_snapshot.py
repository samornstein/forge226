"""Export the active training calendar for an existing hosted dashboard."""
import argparse
import json
import secrets
from pathlib import Path

PLAN_FIELDS = ('athleteId','schemaVersion','version','status','goal','sessions','trainingBlocks',
               'availability','exceptions','timezone','timeAccounting','volumeChanges','sportAccess')
SESSION_FIELDS = ('id','date','slot','sport','title','minutes','baseMinutes','intensity','details',
                  'purpose','blockId','provisional','alternative','successCue','distanceYards',
                  'plannedTimeBasis','profileSteps','optionalSteps','runDose','runDoseEstimated')


def export_plan_snapshot(store, aid):
    from check_state import validate

    saved = store.plan(aid)
    if not saved or saved['state'].get('status') != 'active':
        raise ValueError('Choose an athlete with an approved active plan.')
    state = saved['state']
    check = validate(state)
    if not check['passed']:
        raise ValueError('The active calendar failed validation: ' + ', '.join(check['errors'][:4]))
    plan = {k:state[k] for k in PLAN_FIELDS if k in state}
    plan['sessions'] = [{k:s[k] for k in SESSION_FIELDS if k in s} for s in state['sessions']]
    directory = store.root/'exports'/aid/f'dashboard-v{state["version"]}-{secrets.token_hex(4)}'
    directory.mkdir(parents=True,mode=0o700)
    path = directory/'dashboard-plan.json'
    path.touch(mode=0o600,exist_ok=False)
    path.write_text(json.dumps(plan,ensure_ascii=False,allow_nan=False),encoding='utf-8')
    return {'planOnlyJson':str(path),'version':state['version'],'sessions':len(plan['sessions'])}


if __name__=='__main__':
    from server import App
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--athlete')
    parser.add_argument('--data-dir',type=Path)
    args=parser.parse_args()
    app=App(root=args.data_dir)
    people=app.store.athletes()
    if not args.athlete and len(people)!=1:
        parser.error('Select an athlete with --athlete.')
    print(json.dumps(export_plan_snapshot(app.store,args.athlete or people[0]['id'])))
