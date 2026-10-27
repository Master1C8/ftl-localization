#!/usr/bin/env python3
"""Read-only guard for this multilingual workflow; never refreshes/reopens FTL."""
import argparse,json
from pathlib import Path
from multilingual_profile_guard import require_live_session

p=argparse.ArgumentParser(description=__doc__);p.add_argument('--run',type=Path,required=True)
print(json.dumps(require_live_session(p.parse_args().run.resolve()),indent=2))
