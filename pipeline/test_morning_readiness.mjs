import test from 'node:test';
import assert from 'node:assert/strict';
import {assess} from './morning_readiness.mjs';

const game={away:'NY',home:'BOS',status:'STATUS_SCHEDULED',completed:false};
const final={away:'SAS',home:'CHI',status:'STATUS_FINAL',completed:true};
const pick={game_id:1,player:'A',stat:'rebounds',line:4.5,pick:'OVER',odds:-110,tier:'suggested'};
const base={today:'2026-12-29',yesterday:'2026-12-28',todayEvents:[game],yesterdayEvents:[final],
 boardGames:[{away:'NYK',home:'BOS'}],boardMeta:{snapshot_id:'abc'},previousPicks:[pick],
 summary:{date:'2026-12-28',picks:[{...pick}],suggested:{pending:0},leans:{pending:0}}};
test('ready only when today and original graded picks match',()=>assert.equal(assess(base).ready,true));
test('missing slate triggers recovery',()=>assert.match(assess({...base,boardGames:[]}).reasons.join(),/missing slate/));
test('wrong price does not count as grading the original pick',()=>assert.match(assess({...base,summary:{...base.summary,picks:[{...pick,odds:-120}]}}).reasons.join(),/incomplete/));
test('missing previous card or stale summary triggers recovery',()=>{
 assert.match(assess({...base,previousPicks:null}).reasons.join(),/card is missing/);
 assert.match(assess({...base,summary:{date:'2026-12-27'}}).reasons.join(),/not published/);
});
test('pending results trigger recovery after all games are final',()=>assert.match(assess({...base,summary:{...base.summary,leans:{pending:1}}}).reasons.join(),/pending/));
test('off-days do not require nonexistent slate or grades',()=>assert.equal(assess({...base,todayEvents:[],yesterdayEvents:[],boardGames:null,boardMeta:null,previousPicks:null,summary:null}).ready,true));
test('postponed games do not require projections',()=>assert.equal(assess({...base,todayEvents:[{...game,status:'STATUS_POSTPONED'}],boardGames:null,boardMeta:null}).ready,true));
