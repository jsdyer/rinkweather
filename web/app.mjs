import { iceDays } from './ice-days.mjs';
import {
  $,
  el,
  box,
  button,
  options,
  read,
  params,
  ready,
  fail,
  download,
  num,
  meter,
} from './common.mjs';
import { labels, norm, title, season, dates, stats, split, matchingDays } from './model.mjs';
const temp = (v) => (Number.isFinite(v) ? v + ' °C' : '—'),
  months = ['Nov', 'Dec', 'Jan', 'Feb', 'Mar', 'Apr'];
const label = (c) =>
  labels[c.toUpperCase()] + (/[ocm]/.test(c) ? ' (also a blank report)' : '');
const css = (c) => 'ice ' + (c === '.' ? 'none' : c.toUpperCase());
async function archive(name) {
  if (!/^calendar-[a-f0-9]{16}\.json\.gz$/.test(name))
    throw Error('Unexpected archive');
  const r = await fetch('./data/' + name);
  if (!r.ok) throw Error('Missing archive');
  const bytes = new Uint8Array(await r.arrayBuffer()),
    stream = new Blob([bytes]).stream();
  return new Response(
    bytes[0] === 31
      ? stream.pipeThrough(new DecompressionStream('gzip'))
      : stream,
  ).json();
}
async function main() {
  const [cfg, meta] = await Promise.all([read('settings'), read('status')]),
    { rinks, weather } = await archive(meta.file);
  const all = rinks.sort((a, b) => title(a).localeCompare(title(b), 'fr')),
    years = Object.keys(weather).reverse();
  const find = (id) => all.find((r) => r.id === id),
    named = (n) => all.find((r) => r.name === n)?.id;
  const opts = all.map((r) => [r.id, title(r)]);
  options(
    $('second'),
    [['', 'One rink only'], ...opts],
    params.get('second') ?? named(cfg.second),
  );
  const partial = (y) =>
    dates(y).at(-1) > meta.last || dates(y)[0] < meta.first;
  options(
    $('winter'),
    years.map((y) => [y, season(y) + (partial(y) ? ' · partial' : '')]),
    params.get('winter') || cfg.winter,
  );
  $('threshold').value = params.get('threshold') || 0;
  $('edition').textContent = 'Historical reports through ' + meta.last + '.';
  $('audit').textContent =
    'Checked ' +
    meta.checked_at.slice(0, 10) +
    '. The calendar uses ' +
    num(meta.reports) +
    ' rows across ' +
    num(all.length) +
    ' borough and rink labels. We excluded ' +
    num(meta.other) +
    ' rows outside the skating name filter and ' +
    num(meta.outside) +
    ' skating rows outside November–April. The displayed archive runs from ' +
    meta.first +
    ' to ' +
    meta.last +
    '.';
  for (const [k, v] of Object.entries(labels))
    $('key').append(box('span', 'legend', el('i', null, css(k)), v));
  let y, ds, picks, series, hits = [];
  function syncHits() {
    const single = picks.length < 2;
    for (const opt of $('match').options) opt.disabled = single && opt.value !== 'open';
    if (single) $('match').value = 'open';
    hits = matchingDays(series, $('match').value);
    for (const id of ['prior', 'next']) $(id).disabled = !hits.length;
    const fallback = $('other-winter');
    fallback.hidden = true;
    if (!hits.length && picks.length) {
      const other = years.find(year => year !== y &&
        matchingDays(picks.map(r => r.years[year] || ''), $('match').value).length);
      if (other) {
        fallback.hidden = false;
        fallback.textContent = 'Show matches in ' + season(other) + (partial(other) ? ' · partial' : '');
        fallback.onclick = () => {
          $('winter').value = other;
          draw();
          if (hits.length) inspect(hits[0]);
          $('match').focus({preventScroll:true});
        };
      }
    }
    $('rink-matches').textContent = (hits.length ? hits.length + (hits.length === 1 ? ' match' : ' matches') : 'No matches') +
      ' this winter. Mixed counts as open. Missing reports are excluded.';
  }
  function step(direction) {
    if (!hits.length) return;
    const i = Number($('day').value);
    const at = direction > 0 ? hits.find(d => d > i) ?? hits[0]
      : hits.findLast(d => d < i) ?? hits.at(-1);
    inspect(at);
  }
  $('prior').onclick = () => step(-1);
  $('next').onclick = () => step(1);
  $('go-reader').onclick = () => {
    $('match').focus({preventScroll:true});
    $('reader').scrollIntoView({block:'center'});
  };
  $('match').onchange = () => {
    syncHits();
    if (hits.length) inspect(hits[0]);
  };
  function inspect(i) {
    $('day').value = i;
    $('day').setAttribute('aria-valuetext', ds[i]);
    $('date').textContent = ds[i];
    $('conditions').replaceChildren(
      ...picks.map((r, j) => el('span', r.name + ' · ' + label(series[j][i]))),
    );
    const w = weather[y][i];
    $('air').textContent = w
      ? 'Airport · low ' +
        temp(w[0]) +
        ' · mean ' +
        temp(w[1]) +
        ' · high ' +
        temp(w[2]) +
        ' · station ' +
        w[3]
      : 'No airport observation for this date.';
    document
      .querySelectorAll('.daily')
      .forEach(
        (n, j) =>
          (n.textContent =
            ds[i] +
            ' · ' +
            label(series[j][i]) +
            ' · Airport high ' +
            temp(w?.[2])),
      );
    document
      .querySelectorAll('#cards .cursor')
      .forEach((n) => n.classList.remove('cursor'));
    document
      .querySelectorAll('#cards [data-day="' + i + '"]')
      .forEach((n) => n.classList.add('cursor'));
  }
  function card(r, s) {
    const t = stats(s),
      p = box('article', 'panel', el('small', r.borough), el('h3', r.name));
    p.append(
      box(
        'div',
        'figures band',
        ...[
          [t.known ? t.days : '—', 'days reported open'],
          [t.known || '—', 'days with status'],
          [t.known ? t.longest : '—', 'longest run (days)'],
        ].map(([v, k]) => box('div', '', el('strong', v), k)),
      ),
    );
    p.append(
      el(
        'p',
        t.days
          ? 'First ' + ds[t.first] + ' · Last ' + ds[t.last]
          : t.known
            ? 'No open report in this selection.'
            : 'No explicit status in this winter.',
        'compact',
      ),
    );
    const cal = el('div', null, 'calendar');
    for (const m of months) cal.append(box('div', 'month', el('b', m)));
    ds.forEach((d, i) => {
      const cell = el('i', null, css(s[i]));
      cell.dataset.day = i;
      cell.title = d + ' · ' + label(s[i]);
      cell.setAttribute('aria-hidden', 'true');
      cal.children[(+d.slice(5, 7) + 1) % 12].append(cell);
    });
    const pick = (e) => {
      if (e.target.dataset.day !== undefined) inspect(+e.target.dataset.day);
    };
    cal.onpointermove = pick;
    cal.onclick = pick;
    const ruler = box('div', 'month ruler');
    for (const day of [1, 5, 10, 15, 20, 25, 31]) {
      const mark = el('span', day);
      mark.style.gridColumn = day + 1;
      ruler.append(mark);
    }
    cal.prepend(ruler);
    p.append(
      cal,
      el('p', null, 'daily'),
      el(
        'small',
        t.mixed +
          ' mixed · ' +
          t.blank +
          ' blank only · ' +
          (ds.length - t.known - t.blank) +
          ' without a report',
      ),
    );
    return p;
  }
  function experiment() {
    const limit = +$('threshold').value;
    $('degrees').textContent = temp(limit);
    let total = 0,
      above = 0;
    $('rates').replaceChildren(
      ...picks.map((r, j) => {
        const p = box('div', 'rate', el('h3', r.name));
        split(series[j], weather[y], limit).forEach(({ yes, n }, i) => {
          const pct = n ? (100 * yes) / n : 0;
          if (i) {
            above += yes;
            total += n;
          }
          p.append(
            el('p', (i ? 'Above ' : 'At or below ') + temp(limit)),
            meter(pct, 100, i ? 'warm' : ''),
            el(
              'strong',
              n
                ? yes + ' of ' + n + ' days · ' + pct.toFixed(1) + '%'
                : 'No paired observations',
            ),
          );
        });
        return p;
      }),
    );
    $('lesson').textContent = !total
      ? 'There are no paired records above this line. Lower it or choose a different winter.'
      : above
        ? 'Above the line, ' +
          above +
          ' of ' +
          total +
          ' paired rink-days included an open report. Even one such day rules out “always closed above this temperature” for these records.'
        : 'All ' +
          total +
          ' paired rink-days above the line had only closed reports. Try another winter before generalizing.';
  }
  function draw(wanted) {
    y = $('winter').value;
    ds = dates(y);
    picks = $('first').value
      ? [
          ...new Set(
            [find($('first').value), find($('second').value)].filter(Boolean),
          ),
        ]
      : [];
    series = picks.map((r) => r.years[y] || '.'.repeat(ds.length));
    $('title').textContent = season(y) + ' · November to April';
    $('scope').textContent =
      (partial(y) ? 'Partial archive at this end of the series. ' : '') +
      (picks.length
        ? 'A day without a report has unknown conditions. Move across the squares for details below.'
        : 'No matching rink. Try another park or borough.');
    for (const id of ['reader', 'lab', 'csv']) $(id).hidden = !picks.length;
    $('cards').replaceChildren(...picks.map((r, i) => card(r, series[i])));
    $('go-reader').hidden = !picks.length;
    syncHits();
    $('day').max = ds.length - 1;
    const start = series.length ? stats(series[0]).first : null;
    inspect(ds.includes(wanted) ? ds.indexOf(wanted) : (start ?? 75));
    experiment();
    $('years').replaceChildren(
      ...(picks.length ? years : []).map((year) => {
        const b = button(
          season(year) + (partial(year) ? ' · partial' : ''),
          () => {
            $('winter').value = year;
            draw();
            $('winter').focus();
            $('season').scrollIntoView();
          },
          'season',
        );
        b.setAttribute('aria-pressed', String(year === y));
        for (const r of picks) {
          const t = stats(r.years[year] || '');
          b.append(
            box(
              'span',
              'annual',
              el('span', r.name),
              meter(t.days, 182),
              el(
                'strong',
                t.known
                  ? t.days + ' open / ' + t.known + ' known'
                  : t.blank
                    ? 'Blank only'
                    : 'No reports',
              ),
            ),
          );
        }
        return b;
      }),
    );
  }
  function search(id, date) {
    const words = norm($('q').value).split(' '),
      hits = opts.filter(([, name]) =>
        words.every((w) => norm(name).includes(w)),
      );
    options($('first'), hits, id);
    $('count').textContent = 'First rink · ' + hits.length + ' matches';
    draw(date);
  }
  $('q').oninput = () => search($('first').value);
  for (const q of cfg.examples)
    $('examples').append(
      button(q, () => {
        $('q').value = q;
        search();
      }),
    );
  for (const id of ['winter', 'first', 'second']) $(id).onchange = () => draw();
  $('threshold').oninput = experiment;
  $('day').oninput = () => inspect(+$('day').value);
  $('reset').onclick = () => {
    $('match').value = 'open';
    $('q').value = '';
    $('winter').value = cfg.winter;
    $('second').value = named(cfg.second);
    $('threshold').value = 0;
    search(named(cfg.first));
  };
  $('csv').onclick = () =>
    download('montreal-rinks-' + season(y) + '.csv', [
      [
        'date',
        'borough',
        'rink',
        'status',
        'airport low C',
        'mean C',
        'high C',
        'station',
        'city export',
        'licence',
      ],
      ...picks.flatMap((r, j) =>
        ds.map((d, i) => [
          d,
          r.borough,
          r.name,
          label(series[j][i]),
          ...(weather[y][i] || ['', '', '', '']),
          meta.source,
          'Ville de Montréal · CC BY 4.0 · adapted by CoolCode.ca',
        ]),
      ),
    ]);
  search(params.get('first') || named(cfg.first), params.get('date'));
  ready(() => ({
    first: $('first').value,
    second: $('second').value,
    winter: y,
    date: ds[+$('day').value],
    threshold: $('threshold').value,
  }));
  if (cfg.iceDays) iceDays(all, weather, meta, cfg.iceDays);
  if (new URLSearchParams(location.search).get('view') === 'calendar' && params.has('date'))
    $('reader').scrollIntoView();
}
main().catch(fail);
