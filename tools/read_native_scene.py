#!/usr/bin/env python3
"""Require a fresh QA-only observation of the exact owned native FTL scene."""
import argparse, json, time
from pathlib import Path
from multilingual_profile_guard import require_live_session

def read_scene(run, expected=None, tooltip=False):
    run=run.resolve()
    live=require_live_session(run/'native')
    launch=json.loads((run/'native/launch.json').read_bytes())
    state=json.loads((run/'native/scene-state.json').read_bytes())
    assert state['pid']==live['pid'] and state['frame']>0,'Scene belongs to another process'
    assert state['runtimeLocale']==launch['runtimeLocale'],'Native locale differs from selected fixture'
    assert 0<=time.time()-state['timestamp']<10,'Native scene heartbeat is stale'
    assert state['scene']!='unknown','Native scene is not established'
    if expected:assert state['scene'] in expected,('Unexpected native scene',state['scene'],expected)
    if tooltip:assert state['weaponTooltip'],'Artemis title was not drawn in a native InfoBox'
    return {'state':'verified-native-scene','run':str(run),'scene':state,'remainingSeconds':live['remainingSeconds'],
            'boundary':'Native render-path observation only; screenshots still require independent original-image review.'}

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--run',type=Path,required=True);p.add_argument('--expect',nargs='+');p.add_argument('--weapon-tooltip',action='store_true');a=p.parse_args()
    print(json.dumps(read_scene(a.run,a.expect,a.weapon_tooltip),indent=2))
