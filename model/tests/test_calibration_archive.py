"""Ensure archive identity changes with prices or forecasts and contains calibration evidence."""
import json,sys,tempfile
from pathlib import Path
root=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(root/'pipeline'))
from archive_calibration import archive
with tempfile.TemporaryDirectory() as temp:
 p=Path(temp);out=p/'out';out.mkdir();date='2026-12-03'
 (out/f'predictions_{date}.csv').write_text('player,ev\nExample,0.10\n')
 (out/f'trial_longshot_market_blend_{date}.csv').write_text('player,ev\nExample,0.02\n')
 lines=p/'lines.csv';lines.write_text('player,odds\nExample,110\n')
 first=Path(archive(date,str(out),str(lines)));payload=json.loads(first.read_text())
 assert payload['predictions_csv'].endswith('Example,0.10\n')
 assert payload['market_calibration_weights']['reb']>0
 assert payload['calibration_trials']['longshot_market_blend'].endswith('Example,0.02\n')
 assert Path(archive(date,str(out),str(lines)))==first
 lines.write_text('player,odds\nExample,120\n')
 second=Path(archive(date,str(out),str(lines)))
 assert second!=first and first.exists() and second.exists()
 assert not (p/'publish').exists()
print('Private archive preserves distinct source-price snapshots and calibration settings')
