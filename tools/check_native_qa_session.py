#!/usr/bin/env python3
"""Verify an owned, unchanged, live QA session before every CUA segment."""
import argparse
import json
from pathlib import Path
from ru_acl_runtime_review import require_live_session, ROOT

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--run', required=True, type=Path, help='Native run containing launch.json')
args = parser.parse_args()
run = args.run.resolve()
assert run.is_relative_to(ROOT / 'dist/validation'), 'Not a canonical project QA run'
print(json.dumps(require_live_session(run), indent=2))
