# Oculix/Jython 2.7: capture only the verified installed FTL window.
from sikuli import *
import json
import os
import subprocess
import sys
import time

pid = int(sys.argv[1])
window_helper = sys.argv[2]
destination = sys.argv[3]
expected_executable = sys.argv[4]
actual = subprocess.check_output(['/bin/ps', '-p', str(pid), '-o', 'comm=']).strip()
if actual != expected_executable:
    raise RuntimeError('FTL process identity differs; no UI action performed')
apps = [app for app in App.getApps('FTL') if app.getPID() == pid]
if len(apps) != 1:
    raise RuntimeError('Cannot uniquely identify the FTL application')
if not apps[0].focus():
    raise RuntimeError('Could not focus the verified FTL game')
deadline = time.time() + 30
metadata = None
while time.time() < deadline:
    process = subprocess.Popen([window_helper, str(pid)], stdout=subprocess.PIPE)
    output = process.communicate()[0]
    if process.returncode == 0:
        metadata = json.loads(output)
        break
    wait(0.5)
if not metadata:
    raise RuntimeError('The native FTL window did not become ready')
# Retina capture uses native screencapture, as in the proven Stardew runner.
# Wait after the final focus so transient activation notifications can settle.
wait(5)
subprocess.check_call(['/usr/sbin/screencapture', '-x', '-o', '-l', str(metadata['windowId']), destination])
metadata['capture'] = destination
metadata['captureMethod'] = 'Oculix verified PID/focus plus native window-only screencapture for Retina'
metadata['capturedAtUnix'] = time.time()
with open(destination + '.json', 'w') as stream:
    json.dump(metadata, stream, indent=2)
print('FTL_NATIVE_CAPTURE: ' + destination)
