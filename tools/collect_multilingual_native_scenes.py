#!/usr/bin/env python3
"""Capture four guarded native scenes; stop only this run's verified game PID.

Requires the immutable prepared FTL-only input helper and existing owner approval.
No retries, image editing, owner-profile launch or interaction with other apps.
The independent launch supervisor restores product files and profile guards.
"""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import time

from capture_native_scene import capture
from multilingual_profile_guard import require_live_session, stop_owned
from read_native_scene import read_scene

ROOT = Path(__file__).resolve().parents[1]
D = ROOT / 'dist/validation/multilingual-integration-20261026'


def collect(run, output, helper, require_ready_jump=False, settings_only=False, capture_helper=None):
    run, output, helper = run.resolve(), output.resolve(), helper.resolve()
    assert run.is_relative_to(D) and output.is_relative_to(ROOT / 'dist')
    fixture = json.loads((run / 'fixture.json').read_bytes())
    locale = fixture['locale']
    initial = require_live_session(run / 'native')
    pid = initial['pid']
    helper_hash = hashlib.sha256(helper.read_bytes()).hexdigest()
    capture_helper = Path(capture_helper or D / 'capture-ftl-nominal').resolve()
    assert not (settings_only and require_ready_jump)
    progress = {'locale': locale, 'pid': pid, 'helper': str(helper),
                'helperSha256': helper_hash, 'captured': [], 'status': 'running'}

    def save():
        (run / 'collection.json').write_text(json.dumps(progress, indent=2) + '\n')

    def wait(scene, tooltip=False):
        # Native heartbeat is atomic. Poll cheap observations; the full live,
        # archive/hash/deadline gate still runs before every input and capture.
        deadline = time.monotonic() + 8
        stable_since = None
        while time.monotonic() < deadline:
            state = json.loads((run / 'native/scene-state.json').read_bytes())
            assert state['pid'] == pid and state['runtimeLocale'] == fixture['runtimeCode']
            if (0 <= time.time() - state['timestamp'] < 3 and
                    state['scene'] == scene and (not tooltip or state['weaponTooltip']) and
                    state['frame'] > progress.get('lastInputFrame', -1) + 2):
                if stable_since is None:
                    stable_since = time.monotonic()
                elif time.monotonic() - stable_since >= .3:
                    return read_scene(run, [scene], tooltip)
            else:
                stable_since = None
            time.sleep(.1)
        raise RuntimeError(('Native scene transition absent', scene, tooltip, state))

    def input_(action, *coordinates):
        assert hashlib.sha256(helper.read_bytes()).hexdigest() == helper_hash
        assert require_live_session(run / 'native')['pid'] == pid
        before = json.loads((run / 'native/scene-state.json').read_bytes())
        progress['lastInputFrame'] = before['frame']
        progress.setdefault('inputs', []).append({'action': action, 'coordinates': coordinates, 'before': before})
        save()
        result=subprocess.run([str(helper), '--authorization', str(D / 'coregraphics-owner-authorization.json'),
                               '--run', str(run), action, *map(str, coordinates)],capture_output=True,text=True)
        progress['inputs'][-1]['delivery']={'exit':result.returncode,'stdout':result.stdout,'stderr':result.stderr}
        save()
        if result.returncode:
            raise RuntimeError('Bounded FTL input failed: '+result.stderr.strip()+' '+result.stdout.strip())

    def shot(order, key, scene, tooltip=False):
        wait(scene, tooltip)
        filename = f'{locale}-{order:02d}-{key}.png'
        target = output / filename
        if target.exists():
            # Resume unchanged completed frames using their actual prior
            # capture evidence, without recapture or a guessed visual pass.
            records = list(run.parent.glob('*/capture-records/' + target.stem + '.json'))
            matches = []
            for path in records:
                record = json.loads(path.read_bytes())
                if record['path'] == str(target) and record['sha256'] == hashlib.sha256(target.read_bytes()).hexdigest():
                    assert record['locale'] == locale and record['requestedScene'] == scene
                    assert record['weaponTooltipRequired'] == tooltip
                    assert record['archiveSha256'] == fixture['candidateArchiveSha256']
                    assert record['executableSha256'] == fixture['candidateExecutableSha256']
                    assert record['runtimeFiles'] == fixture['runtimeFiles']
                    matches.append(str(path))
            assert len(matches) == 1, 'Existing frame lacks unique matching immutable capture receipt'
            progress.setdefault('reusedRecords', {})[filename] = matches[0]
        else:
            capture(run, scene, target, tooltip, capture_helper)
        progress['captured'].append(filename)
        save()

    def find_weapon(scene):
        # Native equipment placement can differ with localized text. Query the
        # actually printed Artemis title instead of assuming one fixed slot.
        # These are reversible hover candidates in the known weapon row; an
        # unexpected scene still stops immediately. No guessed frame is saved.
        points = [(494,548)] if scene == 'hangar' else [(420,190),(315,190),(525,190),(210,190),(630,190),(735,190)]
        for x,y in points:
            wait(scene)
            input_('hover',x,y)
            observed=wait(scene)
            progress.setdefault('weaponHoverQueries',[]).append({'scene':scene,'point':[x,y],'observation':observed['scene']})
            save()
            if observed['scene']['weaponTooltip']:
                return
        raise RuntimeError('Artemis title absent from every bounded weapon-row hover candidate')

    save()
    try:
        wait('menu')
        input_('click', 1105, 538)
        shot(1, 'settings', 'settings')
        if settings_only:
            progress['status'] = 'captured-pending-restoration-and-review'
            return  # finally still stops only this exact QA PID.
        input_('escape')
        wait('menu')
        input_('click', 1078, 365)
        wait('hangar')
        find_weapon('hangar')
        shot(2, 'hangar-weapon', 'hangar', True)
        input_('click', 1160, 52)
        shot(3, 'newgame-introduction', 'event')
        input_('1')
        wait('gameplay')
        if require_ready_jump:
            observed=wait('gameplay')['scene']
            assert 'paused' in observed and 'ftlState' in observed and 'jumpCaptionPainted' in observed
            if observed['paused']:
                input_('space')
            deadline=time.monotonic()+60
            while True:
                observed=wait('gameplay')['scene']
                if observed['ftlState']==2 and observed['jumpCaptionPainted']:
                    progress['readyJumpRegression']=observed;save();break
                if time.monotonic()>=deadline:raise RuntimeError('Native ready jump caption was not exercised')
                time.sleep(.2)
        input_('i')
        wait('equipment')
        find_weapon('equipment')
        if require_ready_jump:
            observed=wait('equipment',True)['scene']
            assert observed['ftlState']==2 and observed['jumpCaptionPainted'],'Ready jump regressed before equipment capture'
        shot(4, 'equipment-weapon', 'equipment', True)
        progress['status'] = 'captured-pending-restoration-and-review'
    except Exception as error:
        progress['status'] = 'stopped-on-first-unknown-state'
        progress['error'] = str(error)
        try:
            observed=read_scene(run)
            diagnostic=run/('failed-state-'+str(time.time_ns())+'.png')
            capture(run,observed['scene']['scene'],diagnostic,False,capture_helper)
            progress['diagnosticCapture']=str(diagnostic)
        except Exception as diagnostic_error:
            progress['diagnosticCaptureError']=str(diagnostic_error)
        raise
    finally:
        save()
        # Do not terminate a replacement or another owner's FTL session.
        try:
            live = require_live_session(run / 'native', reserve_seconds=0)
        except Exception:
            pass  # The independent supervisor owns deadline/failure restoration.
        else:
            if live['pid'] == pid:
                stop_owned(pid)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--run', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--input-helper', type=Path, required=True)
    parser.add_argument('--require-ready-jump', action='store_true')
    args = parser.parse_args()
    collect(args.run, args.output, args.input_helper,args.require_ready_jump)
