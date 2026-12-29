import {test} from 'node:test';
import assert from 'node:assert/strict';
import {longshotEdges} from './longshots.ts';
import {selectionLabel} from './labels.ts';

test('longshots require an open, model-qualified positive edge and rank by EV',()=>{
 const row=(player_id,odds,ev,tier='lean',game_id=1)=>({player_id,game_id,odds,ev,tier});
 const rows=[row(1,10000,-.2,'pass'),row(2,10000,.1,'pass'),row(3,500,.08),
  row(4,400,.12,'suggested'),row(5,600,.15),row(6,399,.1),row(7,500,.1,'lean',2),
  row(3,800,.03),row(8,100000,.05)];
 assert.deepEqual(longshotEdges(rows,r=>r.game_id===1).map(r=>r.player_id),[4,3,8]);
});

test('binary double-double labels do not display an impossible 0.5+ count',()=>{
 assert.equal(selectionLabel('YES',.5,'triple_double'),'Triple-Double: Yes');
 assert.equal(selectionLabel('NO',.5,'double_double'),'Double-Double: No');
 assert.equal(selectionLabel('YES',4,'rebounds'),'4+ Rebounds');
});
