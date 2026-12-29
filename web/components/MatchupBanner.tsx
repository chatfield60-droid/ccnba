import type {Game,ScoreGame} from '../lib/data';
import {number,teamName,tip} from '../lib/matchup';
export default function MatchupBanner({game,score}:{game:Game;score?:ScoreGame}){
 const home=String(game.home||game.home_team||score?.home||'Home'),away=String(game.away||game.away_team||score?.away||'Away');
 const scored=(score?.status==='final'||score?.status==='live')&&score.home_score!=null&&score.away_score!=null;
 return <section className="projection-score" aria-label={`${teamName(away)} at ${teamName(home)}`}>
 <div className="score-banner-meta"><span>{scored?score.status==='final'?'Final score':'Live score':game.total==null?'Awaiting projection':'Matchup projection'}</span><span>{scored?'Model total '+number(game.total):tip(score?.starts_at)}</span></div>
 <div className="projection-team away"><span className="team-monogram">{away}</span><h3>{teamName(away)}</h3><strong>{scored?score.away_score:number(game.away_pts)}</strong><small>{scored?'Model '+number(game.away_pts):'Projected points'}</small></div>
 <div className="projection-total"><span>{scored?'FINAL TOTAL':'TOTAL'}</span><strong>{scored?Number(score.home_score)+Number(score.away_score):number(game.total)}</strong><small>{scored?score.status:'Expected points'}</small></div>
 <div className="projection-team home"><span className="team-monogram">{home}</span><h3>{teamName(home)}</h3><strong>{scored?score.home_score:number(game.home_pts)}</strong><small>{scored?'Model '+number(game.home_pts):'Projected points'}</small></div>
 </section>}
