"""Refresh prices for an existing locked card without running or republishing it."""
import datetime
import json
import os
from pathlib import Path
import subprocess
import sys
from zoneinfo import ZoneInfo


def run(*args, **kwargs):
    subprocess.run(args, check=True, **kwargs)


day = datetime.datetime.now(ZoneInfo('America/New_York')).date().isoformat()
run('node', 'pipeline/blob.mjs', 'pull')
run('node', 'pipeline/blob.mjs', 'pull-slate', day)
run('node', 'pipeline/blob.mjs', 'pull-meta', day)
board = Path('publish/slates') / day
if not (board/'predictions.json').exists() or not (board/'meta.json').exists():
    print(f'No published card for {day}; waiting for the first model run')
    raise SystemExit(0)
os.environ['BDL_DB'] = 'bdl_nba.sqlite'
with open('lines.csv','w') as output:
    run(sys.executable, 'pipeline/fetch_betstamp_lines.py', '--date', day,
        '--tracked-board', str(board/'predictions.json'), '--captured-quotes', 'tracked-quotes.json', stdout=output)
captured_at = datetime.datetime.now(datetime.timezone.utc)
snapshot = Path('out/price-snapshots') / f"{day}_{captured_at.strftime('%Y%m%dT%H%M%S%fZ')}.json"
snapshot.parent.mkdir(parents=True, exist_ok=True)
snapshot.write_text(json.dumps({'date':day, 'captured_at_utc':captured_at.isoformat(),
                                'quotes':json.loads(Path('tracked-quotes.json').read_text())}, allow_nan=False))
run('node', 'pipeline/blob.mjs', 'push-private', str(snapshot))
run(sys.executable, 'pipeline/live_quotes.py', '--date', day)
run('node', 'pipeline/blob.mjs', 'push-public', str(board/'live-quotes.json'))
