import datetime,os,subprocess,sys,json
from pathlib import Path
from zoneinfo import ZoneInfo
from results_summary import write_summary
pregame_refresh = os.environ.get('PREGAME_REFRESH') == 'true'
ET=ZoneInfo('America/New_York');now=datetime.datetime.now(ET);today=now.date();date=today.isoformat();yesterday=(today-datetime.timedelta(days=1)).isoformat()
print(f'Slate publication for {date} Eastern. Grading through {yesterday}.', flush=True)
def run(*args,stdout=None):subprocess.run(args,check=True,stdout=stdout)
def publish_recent_grades():
    run('node', 'pipeline/blob.mjs', 'pull-history')
    result_file = Path('publish/results/history.json')
    history = json.loads(result_file.read_text()) if result_file.exists() else []
    latest = max((row['date'] for row in history if row['date'] <= yesterday), default=yesterday)
    pending = {row['date'] for row in history if row['result'] == 'pending'}
    missing = {yesterday}
    from datetime import date as calendar_date
    day = calendar_date.fromisoformat(latest) + datetime.timedelta(days=1)
    while day.isoformat() <= yesterday:
        missing.add(day.isoformat())
        day += datetime.timedelta(days=1)
    for day in sorted(pending | missing):
        run('node', 'pipeline/blob.mjs', 'pull-slate', day)
        run('node', 'pipeline/blob.mjs', 'pull-meta', day)
        run('node', 'pipeline/blob.mjs', 'pull-calibration', day)
        run('node', 'pipeline/blob.mjs', 'pull-price-snapshots', day)
        run(sys.executable, 'pipeline/grade.py', '--date', day, '--sync-missing-boxes')
    if result_file.exists():
        summary_file = write_summary(result_file)
        run('node', 'pipeline/blob.mjs', 'push-public', str(result_file), str(summary_file))

def score_previous_longshot_trial():
    try:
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
# NBA seasons are identified by their starting year, including after New Year.
season_start_year = today.year - (today.month < 10)
run(sys.executable,'-m','bdlbox','sync','--seasons',str(season_start_year),'--goat','--date',date)
if not pregame_refresh:
    publish_recent_grades()
try:
 import pickle,warnings
 from sklearn.exceptions import InconsistentVersionWarning
 with warnings.catch_warnings():
  warnings.simplefilter('error',InconsistentVersionWarning)
  with open('minutes_model.pkl','rb') as f:minutes_model=pickle.load(f)
  from bdlbox.minutes import MINUTES_MODEL_REVISION
  if getattr(minutes_model,'training_revision',None)!=MINUTES_MODEL_REVISION:raise ValueError('Minutes model revision changed')
except Exception:run(sys.executable,'-m','bdlbox','train-minutes')
odds_source=os.environ.get('NBA_ODDS_SOURCE','BETSTAMP').upper()
odds_scripts={'BALLDONTLIE':'pipeline/fetch_lines.py','BETSTAMP':'pipeline/fetch_betstamp_lines.py'}
if odds_source not in odds_scripts:raise ValueError(f'Unsupported NBA odds source: {odds_source}')
os.environ['NBA_ODDS_SOURCE']=odds_source
with open('lines.csv','w') as f:run(sys.executable,odds_scripts[odds_source],'--date',date,stdout=f)
if sum(1 for _ in open('lines.csv'))<=1:
 print('No priced lines returned; keeping the last published slate')
 run('node','pipeline/blob.mjs','push-private','bdl_nba.sqlite','minutes_model.pkl')
 if not pregame_refresh:
  score_previous_longshot_trial()
 raise SystemExit(0)
run(sys.executable,'-m','bdlbox','project','--date',date,'--lines','lines.csv','--out','out','--role-grab-go','--calibration-trial')
run('node','pipeline/blob.mjs','pull-board',date)
run(sys.executable,'pipeline/publish.py','--date',date,'--game-db','bdl_nba.sqlite')
run(sys.executable,'pipeline/live_quotes.py','--date',date)
run('node','pipeline/blob.mjs','push-public',*[str(x) for x in (Path('publish/slates')/date).glob('*.json')])

Path('publish/slates/latest.json').write_text(json.dumps({'date':date}))
run('node','pipeline/blob.mjs','push-public','publish/slates/latest.json')
from archive_calibration import archive
calibration_archive=archive(date)
run('node','pipeline/blob.mjs','push-private','bdl_nba.sqlite','minutes_model.pkl',calibration_archive)
print(f'Private +400 to +599 longshot trial archived for {date}')

if not pregame_refresh:
    score_previous_longshot_trial()
