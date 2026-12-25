import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { gunzipSync } from 'node:zlib';
import { dates } from '../web/model.mjs';
import { matchingHighs, matchedRinks, choose, readerLink } from '../web/matched-days.mjs';

const bytes = file => readFileSync(new URL('../web/data/'+file,import.meta.url));
const settings = JSON.parse(bytes('settings.json')).iceDays;
const { weather, rinks } = JSON.parse(gunzipSync(bytes(JSON.parse(bytes('status.json')).file)));
const matches = matchingHighs(rinks, weather, settings);

test('Two February 21 reports use only labels present on both dates',()=>{
  const {pair,missing}=choose(matches,settings,null);
  assert.equal(missing,false);
  assert.equal(pair.id,'2015-02-21.2025-02-21');
  assert.deepEqual([pair.a.high,pair.b.high],[-7.6,-7.6]);
  assert.deepEqual([pair.a.status.size,pair.b.status.size],[155,191]);
  assert.deepEqual([pair.left,pair.right,pair.total,pair.changed],[108,148,148,40]);
  const diff=matchedRinks(rinks,pair,true);
  assert.equal(diff.length,40);
  assert.ok(diff.every(r=>pair.a.status.get(r.id)==='C' && pair.b.status.get(r.id)==='O'));
  for(const side of [pair.a,pair.b]){
    const link = new URL(readerLink(diff[0].id,side),'https://coolcode.ca/rinkweather/');
    const p=new URLSearchParams(link.hash.slice(1));
    assert.equal(p.get('first'),diff[0].id);
    assert.equal(p.get('second'),'');
    assert.equal(p.get('date'),dates(p.get('winter'))[side.index]);
  }
  assert.equal(choose(matches,settings,'broken').missing,true);
});

test('Three days, one day, and all exact airport matches',()=>{
  for (const [i,days,all,first,last] of [[1,3,34,27,5],[2,1,118,93,110]]){
    const {pair}=choose(matches,settings,settings.examples[i].id);
    assert.deepEqual([pair.interval,pair.total,pair.left,pair.right],[days,all,first,last]);
  }
  assert.equal(matches.length,1291);
  assert.equal(new Set(matches.map(p=>p.id)).size,matches.length);
  for(const pair of matches) {
    const {a,b}=pair;
    assert.ok(a.iso<b.iso && a.high===b.high && pair.total>=settings.minimum);
    const list=matchedRinks(rinks,pair,false);
    assert.equal(list.length,pair.total);
    assert.equal(matchedRinks(rinks,pair,true).length,pair.changed);
    for (const [day,n] of [[a,pair.left],[b,pair.right]]) {
      assert.equal(list.filter(r=>r.years[day.winter][day.index].toUpperCase()==='O').length,n);
    }
  }
});

test('Additional labels, blanks, mixed, absent, minimum count and missing weather',()=>{
  const col=dates(2020).indexOf('2021-01-01');
  const rows=Array.from({length:col+5},()=>null);
  rows[col]=rows[col+1]=[0,0,0,settings.station];
  rows[col+2]=[0,0,0,'other'];
  rows[col+3]=[0,0,null,settings.station];
  rows[col+4]=[0,0,0.1,settings.station];
  const extra=['co','OC','mO','.O','OU','MO','OO'].map((s,i)=>({id:'r'+i,years:{2020:'.'.repeat(col)+s+'OOO'}}));
  const find=minimum=>matchingHighs(extra,{2020:rows},{...settings,minimum});
  assert.equal(find(4).length,0);
  assert.equal(find(3).length,1);
  const [pair]=find(3);
  assert.deepEqual([pair.left,pair.right,pair.changed],[2,2,2]);
  assert.deepEqual(matchedRinks(extra,pair,true).map(r=>r.id),['r0','r1']);
  assert.equal(choose([],settings,null).pair,undefined);
});
