#!/usr/bin/env python3
"""Serial owned native capture queue, with immutable Python dependency snapshots."""
import argparse
import contextlib
from datetime import datetime, timezone
import hashlib
import importlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
FILES = ['run_multilingual_capture_queue.py', 'run_multilingual_native_qa.py',
         'ftl_native_qa_input.py',
         'native_capture_compatibility.py',
         'native_renderer_compatibility.py',
         'native_single_word_compatibility.py',
         'native_hangar_placement_compatibility.py',
         'multilingual_profile_guard.py', 'native_fixture_files.py',
         'check_multilingual_session.py', 'read_native_scene.py',
         'capture_native_scene.py', 'collect_multilingual_native_scenes.py',
         'check_multilingual_capture_batch.py']


def work(batch, snapshot, helper, mouse_filter, locales, overrides):
    sys.path.insert(0, str(snapshot))
    collector = importlib.import_module('collect_multilingual_native_scenes')
    capture = importlib.import_module('capture_native_scene')
    checker = importlib.import_module('check_multilingual_capture_batch')
    scene = importlib.import_module('read_native_scene')
    collector.ROOT = capture.ROOT = ROOT
    collector.D = ROOT / 'dist/validation/multilingual-integration-20261026'
    D = collector.D
    manifest = json.loads((batch / 'manifest.json').read_bytes())
    input_backend=manifest.get('inputBackend','coregraphics')
    assert input_backend in ['coregraphics','native-bridge']
    settings_only=manifest.get('captureSettingsOnly',False)
    if settings_only:
        assert manifest['scenes']==[{'order':1,'key':'settings','nativeScene':'settings'}]
        assert not manifest.get('requireReadyJumpLocales')
    assert all(locale in manifest['locales'] for locale in locales)
    pins = json.loads((snapshot / 'pins.json').read_bytes())
    native_pins = json.loads((snapshot / 'native-helper-pins.json').read_bytes())
    status = {'pid': os.getpid(), 'snapshot': str(snapshot), 'locales': locales,
              'completed': [], 'status': 'starting', 'at': datetime.now(timezone.utc).isoformat()}

    def save(**delta):
        status.update(delta)
        (snapshot.parent / 'status.json').write_text(json.dumps(status, indent=2) + '\n')
        (batch / 'queue-status.json').write_text(json.dumps(status, indent=2) + '\n')
        print(json.dumps(delta), flush=True)

    def verify_pins():
        assert {name: hashlib.sha256((snapshot / name).read_bytes()).hexdigest() for name in FILES} == pins
        assert {name: hashlib.sha256((snapshot / name).read_bytes()).hexdigest() for name in native_pins} == native_pins

    save()
    for locale in locales:
        stop_request=batch/'stop-after-locale.json'
        if stop_request.exists():
            request=json.loads(stop_request.read_bytes())
            assert request['kind']=='stop-after-restored-locale' and request['batch']==str(batch) and request['reason']
            save(status='stopped-after-restored-locale',stopRequest=request)
            return
        verify_pins()
        run = batch / 'runs' / overrides.get(locale, locale)
        assert not run.exists(), 'Reconcile an existing run; never overwrite or silently retry'
        arguments = {'locale': locale, 'payload': str(Path(manifest.get('textArchiveDirectory',D / 'native-text-21-final-001'))),
                     'native': str(D / 'native-all-locales'),
                     'renderer': manifest['rendererDirectory'] + '/FTLMultilingual.dylib',
                     'run': str(run), 'seconds': 600, 'helper_directory': str(snapshot), 'input_backend':input_backend}
        arguments['renderer_update']=manifest.get('rendererUpdate',False)
        bootstrap = "import sys,json;from pathlib import Path;from types import SimpleNamespace;sys.path.insert(0,sys.argv[1]);import run_multilingual_native_qa as m;m.ROOT=Path(sys.argv[2]);a=json.loads(sys.argv[3]);a={k:Path(v) if k in ['payload','native','renderer','run','helper_directory'] else v for k,v in a.items()};m.run(SimpleNamespace(**a))"
        log_path = snapshot.parent / (locale + '-supervisor.log')
        with log_path.open('xb') as log:
            process = subprocess.Popen([sys.executable, '-B', '-c', bootstrap,
                                        str(snapshot), str(ROOT), json.dumps(arguments)], stdout=log, stderr=subprocess.STDOUT)
            save(locale=locale, run=str(run), supervisorPid=process.pid, status='waiting-native-menu')
            filter_process = None
            try:
                deadline = time.monotonic() + 100
                while time.monotonic() < deadline:
                    assert process.poll() is None, 'Native supervisor exited; inspect its exact log/restoration'
                    path = run / 'native/scene-state.json'
                    if path.exists() and json.loads(path.read_bytes())['scene'] == 'menu':
                        scene.read_scene(run, ['menu'])
                        break
                    time.sleep(.2)
                else:
                    raise RuntimeError('Native menu not ready before bounded startup deadline')
                filter_log = None
                # Native UI hover flags can otherwise be overwritten by an
                # untagged mouse event before the injected native click. Keep
                # the same exact-PID filter for both backends; it never blocks
                # the owner's pointer or events routed to another application.
                if input_backend in ['coregraphics','native-bridge']:
                    filter_log = (snapshot.parent / (locale + '-mouse-isolation.log')).open('xb')
                    filter_process = subprocess.Popen([str(mouse_filter), '--run', str(run)], stdout=filter_log, stderr=subprocess.STDOUT)
                    deadline = time.monotonic() + 5
                    while time.monotonic() < deadline:
                        assert filter_process.poll() is None, 'Mouse isolation exited; no capture input allowed'
                        path = run / 'native/input-isolation.json'
                        if path.exists() and json.loads(path.read_bytes()).get('active') is True:
                            break
                        time.sleep(.1)
                    else:
                        raise RuntimeError('PID-only mouse isolation did not become ready')
                    save(mouseIsolationPid=filter_process.pid, mouseIsolationExecutable=str(mouse_filter))
                result = subprocess.run([str(helper), '--authorization', str(D / 'coregraphics-owner-authorization.json'),
                                         '--run', str(run), 'activate'], capture_output=True, text=True)
                (run / 'activation.json').write_text(json.dumps({'exit': result.returncode, 'stdout': result.stdout, 'stderr': result.stderr}, indent=2))
                if result.returncode:
                    # No input was sent to another application. The coordinator
                    # can raise this exact guarded app through CUA and signal it.
                    save(status='coordinator-raise-required')
                    ready = run / 'coordinator-raised'
                    deadline = time.monotonic() + 180
                    while not ready.exists() and time.monotonic() < deadline:
                        assert process.poll() is None
                        time.sleep(.25)
                    assert ready.exists(), 'No activation acknowledgement; independent supervisor retains deadline ownership'
                save(status='capturing')
                with (run/'collection-stdout.log').open('x') as capture_log,contextlib.redirect_stdout(capture_log):
                    collector.collect(run, Path(manifest['screenshotsDirectory']), helper,
                                      locale in manifest.get('requireReadyJumpLocales',[]),
                                      settings_only=settings_only,capture_helper=snapshot/'capture-ftl-nominal')
                assert process.wait(timeout=40) == 0, 'Restoration supervisor failed; inspect exact log'
                if filter_process is not None:
                    assert filter_process.wait(timeout=5) == 0, 'Input filter did not finish normally'
                    filter_log.close()
                checker.check(batch)
                status['completed'].append(locale)
                save(status='locale-restored')
            except Exception as error:
                save(status='stopped-first-failure', error=str(error))
                # The independent bounded supervisor owns any remaining game,
                # save guards and restoration; do not kill a server/app by name.
                raise
            finally:
                if filter_process is not None and filter_process.poll() is None and process.poll() is not None:
                    filter_process.terminate()  # Only this exact task-created mouse tap process.
                    filter_process.wait(timeout=5)
    save(status='capture-complete-restored')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--batch', type=Path, required=True)
    parser.add_argument('--input-helper', type=Path, required=True)
    parser.add_argument('--input-filter', type=Path, required=True)
    parser.add_argument('--locales', nargs='+', required=True)
    parser.add_argument('--queue-id', required=True)
    parser.add_argument('--run-overrides', default='{}')
    args = parser.parse_args()
    batch = args.batch.resolve()
    assert batch.is_relative_to(ROOT / 'dist')
    assert Path(args.queue_id).name == args.queue_id
    snapshot = batch / args.queue_id / 'source'
    snapshot.mkdir(parents=True)
    for name in FILES:
        shutil.copyfile(ROOT / 'tools' / name, snapshot / name)
    (snapshot / 'pins.json').write_text(json.dumps({name: hashlib.sha256((snapshot / name).read_bytes()).hexdigest() for name in FILES}, indent=2))
    for path,name in [(args.input_helper.resolve(),'ftl-owned-input'),(args.input_filter.resolve(),'isolate-ftl-qa-mouse')]:
        shutil.copy2(path,snapshot / name)
    for name in ['ftl_owned_input.swift','isolate_ftl_qa_mouse.swift']:
        shutil.copyfile(ROOT/'tools'/name,snapshot/name)
    shutil.copy2(ROOT/'dist/validation/multilingual-integration-20261026/capture-ftl-nominal',snapshot/'capture-ftl-nominal')
    shutil.copyfile(ROOT/'tools/capture_ftl_nominal.swift',snapshot/'capture_ftl_nominal.swift')
    (snapshot / 'native-helper-pins.json').write_text(json.dumps({name:hashlib.sha256((snapshot/name).read_bytes()).hexdigest() for name in ['ftl-owned-input','isolate-ftl-qa-mouse','ftl_owned_input.swift','isolate_ftl_qa_mouse.swift','capture-ftl-nominal','capture_ftl_nominal.swift']},indent=2))
    bootstrap = "import sys,json;from pathlib import Path;sys.path.insert(0,sys.argv[1]);import run_multilingual_capture_queue as m;m.ROOT=Path(sys.argv[2]);m.work(Path(sys.argv[3]),Path(sys.argv[1]),Path(sys.argv[1])/'ftl-owned-input',Path(sys.argv[1])/'isolate-ftl-qa-mouse',json.loads(sys.argv[4]),json.loads(sys.argv[5]))"
    os.execv(sys.executable, [sys.executable, '-B', '-c', bootstrap, str(snapshot), str(ROOT),
                             str(batch), json.dumps(args.locales), args.run_overrides])
