"""Keep source prices and internal forecast evidence in PRIVATE Blob only."""
import datetime,hashlib,json,os
from pathlib import Path

def archive(date,out='out',lines='lines.csv'):
    from bdlbox.config import ModelConfig
    forecasts=Path(out,f'predictions_{date}.csv').read_text()
    prices=Path(lines).read_text()
    cfg=ModelConfig()
    meta=Path('publish','slates',date,'meta.json')
    public_snapshot_id=json.loads(meta.read_text()).get('snapshot_id') if meta.exists() else None
    payload={'public_snapshot_id':public_snapshot_id,'date':date,'created_at_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),
             'odds_source':os.environ.get('NBA_ODDS_SOURCE','BALLDONTLIE'),
             'source_commit':os.environ.get('GITHUB_SHA','local'),
             'forecast_sha256':hashlib.sha256(forecasts.encode()).hexdigest(),
             'lines_sha256':hashlib.sha256(prices.encode()).hexdigest(),
             'calibration_weights':cfg.calib_w,'market_calibration_weights':cfg.calib_w_market,
             'predictions_csv':forecasts,'lines_csv':prices}
    public_file = meta.with_name('predictions.json')
    if public_snapshot_id and public_file.exists():
        payload['public_predictions'] = json.loads(public_file.read_text())
        payload['published_at_utc'] = payload['created_at_utc']
    payload['calibration_trials'] = {
        name: Path(out, f'trial_{name}_{date}.csv').read_text()
        for name in ('remove_uplift', 'rebounds_only', 'longshot_market_blend', 'grab_go_roles')
        if Path(out, f'trial_{name}_{date}.csv').exists()
    }
    # Content-addressed forecasts/prices preserve every distinct refresh, without overwriting old picks.
    identity=hashlib.sha256(json.dumps({k:v for k,v in payload.items() if k!='created_at_utc'},sort_keys=True).encode()).hexdigest()
    dest=Path(out,'calibration',f'{date}_{identity}.json');dest.parent.mkdir(parents=True,exist_ok=True)
    dest.write_text(json.dumps(payload,allow_nan=False))
    return str(dest)
