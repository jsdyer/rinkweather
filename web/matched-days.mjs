import { dates } from './model.mjs';

// The reader counts any report of opening. The match requires a single,
// unambiguous status at each rink on BOTH dates. A blank alongside one
// explicit status (lower case) preserves the explicit status.
export function matchingHighs(rinks, weather, cfg) {
  const groups = new Map(), pairs = [];
  for (const winter of Object.keys(weather).sort()) {
    if (+winter < cfg.firstWinter || +winter > cfg.lastWinter) continue;
    const rows = rinks.filter(r => r.years[winter]);
    dates(winter).forEach((iso, i) => {
      if (!['12','01','02','03'].includes(iso.slice(5,7))) return;
      const obs = weather[winter][i];
      if (obs?.[3] !== cfg.station || !Number.isFinite(obs[2])) return;
      const status = new Map();
      for (const row of rows) {
        const code = row.years[winter][i]?.toUpperCase();
        if (code === 'O' || code === 'C') status.set(row.id, code);
      }
      if (status.size < cfg.minimum) return;
      const day = { iso, winter, high: obs[2], status, index:i };
      if (!groups.has(day.high)) groups.set(day.high, []);
      const previous = groups.get(day.high);
      for (const a of previous) {
        let total=0, left=0, right=0, changed=0;
        for (const [id,code] of status) {
          const before=a.status.get(id);
          if (!before) continue;
          total++;
          if (code !== before) changed++;
          if (before === 'O') left++;
          if (code === 'O') right++;
        }
        if (total < cfg.minimum) continue;
        const interval = (Date.parse(iso)-Date.parse(a.iso))/86400000;
        pairs.push({id:a.iso+'.'+iso,a,b:day,total,left,right,changed,interval});
      }
      previous.push(day);
    });
  }
  return pairs.sort((x,y) => y.changed-x.changed || x.id.localeCompare(y.id));
}

export function choose(pairs, cfg, requested) {
  const match = pairs.find(p=>p.id===requested);
  const best = match || pairs.find(p=>p.id===cfg.examples[0]?.id) || pairs[0];
  return { pair:best, missing: requested !== null && !match };
}

export function matchedRinks(rinks,pair,onlyChanges) {
  return rinks.filter(r=>{
    const a=pair.a.status.get(r.id), b=pair.b.status.get(r.id);
    return a && b && (!onlyChanges || a!==b);
  });
}

export function readerLink(id, day) {
  return '?view=calendar#'+new URLSearchParams({
    first:id,second:'',winter:day.winter,date:day.iso,threshold:'0',
  });
}
