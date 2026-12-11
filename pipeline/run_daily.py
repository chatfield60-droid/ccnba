import datetime,os,subprocess,sys,json
from pathlib import Path
from zoneinfo import ZoneInfo
ET=ZoneInfo('America/New_York');now=datetime.datetime.now(ET);today=now.date();date=today.isoformat();yesterday=(today-datetime.timedelta(days=1)).isoformat()
expected_cron='17 4,7,10,13,16,19 * * *' if now.utcoffset().total_seconds()==-4*3600 else '17 5,8,11,14,17,20 * * *'
if os.environ.get('GITHUB_EVENT_NAME')=='schedule' and os.environ.get('SCHEDULE_CRON')!=expected_cron:raise SystemExit(0)
def run(*args,stdout=None):subprocess.run(args,check=True,stdout=stdout)
def score_previous_longshot_trial():
    try:
        run('node', 'pipeline/blob.mjs', 'pull-calibration', yesterday)
        archives = sorted(Path('out/calibration').glob(f'{yesterday}_*.json'))
        if not archives:
            return
        report = Path(f'out/calibration-results/{yesterday}.json')
        run(sys.executable, 'research/score_calibration_trial.py', *map(str, archives),
            '--db', 'bdl_nba.sqlite', '--output', str(report))
        if report.exists():
            run('node', 'pipeline/blob.mjs', 'push-private', str(report))
            print(f'Private longshot trial results archived for {yesterday}')
    except subprocess.CalledProcessError as error:
        print(f'::warning::Longshot trial scoring for {yesterday} failed (exit {error.returncode})')

run('node','pipeline/blob.mjs','pull')
if not Path('bdl_nba.sqlite').exists():raise SystemExit('Seed private Blob with bdlbox_data.zip before first run')
os.environ.update(BDL_DB='bdl_nba.sqlite',BDL_TIER='GOAT')
run(sys.executable,'-m','bdlbox','sync','--seasons',str(today.year),'--goat','--date',date)
try:
 import pickle,warnings
 from sklearn.exceptions import InconsistentVersionWarning
 with warnings.catch_warnings():
  warnings.simplefilter('error',InconsistentVersionWarning)
  with open('minutes_model.pkl','rb') as f:minutes_model=pickle.load(f)
  from bdlbox.minutes import MINUTES_MODEL_REVISION
  if getattr(minutes_model,'training_revision',None)!=MINUTES_MODEL_REVISION:raise ValueError('Minutes model revision changed')
except Exception:run(sys.executable,'-m','bdlbox','train-minutes')
odds_source=os.environ.get('NBA_ODDS_SOURCE','BALLDONTLIE').upper()
odds_scripts={'BALLDONTLIE':'pipeline/fetch_lines.py','BETSTAMP':'pipeline/fetch_betstamp_lines.py'}
if odds_source not in odds_scripts:raise ValueError(f'Unsupported NBA odds source: {odds_source}')
os.environ['NBA_ODDS_SOURCE']=odds_source
with open('lines.csv','w') as f:run(sys.executable,odds_scripts[odds_source],'--date',date,stdout=f)
if sum(1 for _ in open('lines.csv'))<=1:
 print('No priced lines returned; keeping the last published slate')
 run('node','pipeline/blob.mjs','pull-history',yesterday)
 run(sys.executable,'pipeline/grade.py','--date',yesterday)
 run('node','pipeline/blob.mjs','push-private','bdl_nba.sqlite','minutes_model.pkl')
 if Path('publish/results/history.json').exists():run('node','pipeline/blob.mjs','push-public','publish/results/history.json')
 score_previous_longshot_trial()
 raise SystemExit(0)
run(sys.executable,'-m','bdlbox','project','--date',date,'--lines','lines.csv','--out','out','--calibration-trial')
run('node','pipeline/blob.mjs','pull-slate',date)
run(sys.executable,'pipeline/publish.py','--date',date,'--game-db','bdl_nba.sqlite')
from archive_calibration import archive
calibration_archive=archive(date)
run('node','pipeline/blob.mjs','pull-history',yesterday)
run(sys.executable,'pipeline/grade.py','--date',yesterday)
run('node','pipeline/blob.mjs','push-private','bdl_nba.sqlite','minutes_model.pkl',calibration_archive)
print(f'Private +400 to +599 longshot trial archived for {date}')
run('node','pipeline/blob.mjs','push-public',*[str(x) for x in (Path('publish/slates')/date).glob('*.json')])
if Path('publish/results/history.json').exists():run('node','pipeline/blob.mjs','push-public','publish/results/history.json')

Path('publish/slates/latest.json').write_text(json.dumps({'date':date}))
run('node','pipeline/blob.mjs','push-public','publish/slates/latest.json')

score_previous_longshot_trial()
