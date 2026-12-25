import { $, el, button, options, num } from './common.mjs';
import { title, season } from './model.mjs';
import { matchingHighs, matchedRinks, choose, readerLink } from './matched-days.mjs';

const get = id => $('ice-'+id);
const formatter = new Intl.DateTimeFormat('en-CA',{month:'short',day:'numeric',year:'numeric',timeZone:'UTC'});
const date = day => formatter.format(new Date(day.iso));
const temp = day => String(day.high).replace('-','−')+'°C';
const status = (day,id) => day.status.get(id)==='O'?'Open':'Closed';

export function iceDays(rinks, weather, meta, cfg) {
  const pairs = matchingHighs(rinks, weather, cfg);
  const query = new URLSearchParams(location.search);
  const initial = choose(pairs,cfg,query.get('ice'));
  if (!initial.pair) return;
  const panel=get('days'), select=get('select'), picker=get('rink');
  let current=initial.pair;
  let changes=query.get('changes')==='1' && current.changed>0;
  const marked = new Map();
  const examples = new Map();
  const byId = new Map(pairs.map(p=>[p.id,p]));
  const rink = new Map(rinks.map(r=>[r.id,r]));
  const ordered=[];
  const groups=['Same month and day','Up to a week apart','Same month','Other pairs'].map(label=>{
    const group=el('optgroup');
    group.label=label;
    return group;
  });
  for (const p of pairs) {
    const a=p.a.iso, b=p.b.iso;
    const index=a.slice(5)===b.slice(5)?0:p.interval<=7?1:a.slice(5,7)===b.slice(5,7)?2:3;
    groups[index].append(new Option(date(p.a)+' / '+date(p.b)+' · '+temp(p.a),p.id));
  }
  for (const group of groups) {
    if (!group.children.length) continue;
    group.label+=' · '+group.children.length;
    for (const option of group.children) ordered.push(byId.get(option.value));
    select.append(group);
  }
  for (const {id,label} of cfg.examples) {
    if (!byId.has(id)) continue;
    const b=button(label,()=>selectPair(byId.get(id)));
    b.dataset.ice=id;
    examples.set(id,b);
    get('examples').append(b);
  }
  get('city').href=meta.source;
  get('federal').href=meta.weather.find(url=>url.includes('CLIMATE_IDENTIFIER='+cfg.station+'&')) ||
    'https://api.weather.gc.ca/collections/climate-daily?f=html';
  get('method').textContent='We matched '+num(pairs.length)+' date pairs with identical daily highs at Montréal-Trudeau (station '+cfg.station+'). Each pair has at least '+cfg.minimum+' rink labels with clear reports on both dates. We compare December through March in winters '+season(cfg.firstWinter)+' to '+season(cfg.lastWinter)+', ordered within each group by how many rinks changed status. Archive checked '+meta.checked_at.slice(0,10)+'.';

  let previous;
  function inspect(id,write=true) {
    const r=rink.get(id);
    if (!r || !marked.has(id)) return;
    picker.value=id;
    for (const mark of marked.get(previous) || []) mark.classList.remove('id-selected');
    for (const mark of marked.get(id)) mark.classList.add('id-selected');
    previous=id;
    get('place').textContent=title(r);
    for (const [key,day] of [['first',current.a],['second',current.b]]) {
      const link=get(key);
      link.textContent=date(day)+' · '+status(day,id);
      link.href=readerLink(id,day);
    }
    const params=new URLSearchParams({ice:current.id,rink:id});
    if (changes) params.set('changes','1');
    get('share').href='?'+params.toString()+'#ice-days';
    if (write) {
      get('warning').hidden=true;
      history.replaceState(null,'',get('share').getAttribute('href'));
    }
  }
  function selectPair(pair, keep=false, write=true) {
    current=pair;
    const {a,b,total,left,right,changed}=pair;
    select.value=pair.id;
    if (!keep || !changed) changes=false;
    const visible=matchedRinks(rinks,pair,changes);
    const requested=!write?query.get('rink'):keep?picker.value:null;
    const differing=visible.find(r=>a.status.get(r.id)!==b.status.get(r.id));
    const selected=visible.find(r=>r.id===requested) || differing || visible[0];
    options(picker,visible.map(r=>[r.id,title(r)]),selected.id);
    for (const [id,btn] of examples) btn.setAttribute('aria-pressed',id===pair.id);
    get('question').textContent='Same high of '+temp(a)+'. Same rinks open?';
    get('context').textContent='Compare '+total+' rinks that reported a clear status on both dates.';
    const opened=right-(left+right-changed)/2;
    const closed=changed-opened;
    get('answer').textContent=changes?
      'Showing only the '+changed+' of '+total+' rinks that switched status.':
      changed===0?'Every matched rink reported the same status on both dates.':
      (opened && closed ? opened+' went from closed to open. '+closed+' went from open to closed.':
       changed+' '+(changed===1?'rink':'rinks')+' reported '+(opened?'closed on the first date and open on the second.':'open on the first date and closed on the second.'));
    get('coverage').textContent=date(a)+' had '+a.status.size+' clear reports by rink. '+date(b)+' had '+b.status.size+'. Only the '+total+' matching labels enter the totals. These counts describe that group, not every rink in Montréal.';
    get('change').setAttribute('aria-pressed',changes);
    get('change').disabled=!changed;
    get('change').textContent=changes?'Show all '+total:'Only changes ('+changed+')';
    marked.clear();
    for (const [key,day,count] of [['a',a,left],['b',b,right]]) {
      get('date-'+key).textContent=date(day);
      get('score-'+key).textContent=changes?
        (key==='a'?closed:opened)+' of '+changed+' open':
        count+' of '+total+' open';
      const grid=get('grid-'+key);
      grid.replaceChildren(...visible.map(r=>{
        const cell=el('span',null,day.status.get(r.id)==='O'?'id-open':'id-closed');
        cell.title=title(r)+' · '+status(day,r.id);
        cell.dataset.rink=r.id;
        cell.onclick=()=>inspect(r.id);
        if (!marked.has(r.id)) marked.set(r.id,[]);
        marked.get(r.id).push(cell);
        return cell;
      }));
      // Marks mirror the keyboard-accessible picker and its two date links.
      grid.setAttribute('aria-hidden','true');
    }
    inspect(selected.id,write);
    get('warning').hidden=write || !(initial.missing || (requested && requested!==selected.id));
  }
  get('change').onclick=()=>{changes=!changes;selectPair(current,true)};
  select.onchange=()=>selectPair(byId.get(select.value));
  picker.onchange=()=>inspect(picker.value);
  get('next').onclick=()=>selectPair(ordered[(select.selectedIndex+1)%ordered.length]);
  selectPair(current,changes,false);
  function reveal() {
    panel.hidden=false;
    get('invite').hidden=true;
    panel.scrollIntoView();
  }
  get('invite').onclick=()=>{inspect(picker.value);reveal(); get('question').focus({preventScroll:true})};
  if (query.has('ice') || location.hash==='#ice-days') reveal();
  else if (!location.hash && matchMedia('(min-width:780px)').matches) panel.hidden=false;
  else get('invite').hidden=false;
}
