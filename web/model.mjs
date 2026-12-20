export const labels = {
  O: 'Open',
  C: 'Closed',
  M: 'Mixed',
  U: 'Status blank',
  '.': 'No report',
};
export const norm = (s) =>
  s
    .normalize('NFD')
    .replace(/\p{M}/gu, '')
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, ' ')
    .trim();
export const title = (r) => r.name + ' · ' + r.borough;
export const season = (y) => y + '–' + String(+y + 1).slice(-2);
export function dates(y) {
  const out = [];
  for (let t = Date.UTC(+y, 10, 1); t < Date.UTC(+y + 1, 4, 1); t += 86400000)
    out.push(new Date(t).toISOString().slice(0, 10));
  return out;
}
export const open = (c) => 'OM'.includes(c.toUpperCase());
export function stats(series) {
  let days = 0,
    known = 0,
    mixed = 0,
    first = null,
    last = null,
    run = 0,
    longest = 0,
    blank = 0;
  for (const [i, c] of [...series.toUpperCase()].entries()) {
    if (open(c)) {
      days++;
      first ??= i;
      last = i;
      longest = Math.max(longest, ++run);
    } else run = 0;
    if ('OCM'.includes(c)) known++;
    if (c === 'M') mixed++;
    if (c === 'U') blank++;
  }
  return { days, known, mixed, first, last, longest, blank };
}
export function split(series, weather, threshold) {
  const bins = [
    { yes: 0, n: 0 },
    { yes: 0, n: 0 },
  ];
  [...series.toUpperCase()].forEach((c, i) => {
    const high = weather[i]?.[2];
    if (!Number.isFinite(high) || !'OCM'.includes(c)) return;
    const bin = bins[Number(high > threshold)];
    bin.n++;
    if (open(c)) bin.yes++;
  });
  return bins;
}

// The archive counts mixed reports as an open report. Missing or blank
// statuses must never count as a closure when comparing two rinks.
export function matchingDays(series, mode) {
  if (!series.length) return [];
  const indices = [];
  [...series[0].toUpperCase()].forEach((a, i) => {
    const b = series[1]?.[i]?.toUpperCase();
    if (mode === 'open' && open(a)) indices.push(i);
    if (mode === 'both' && b && open(a) && open(b)) indices.push(i);
    if (mode === 'split' && b && ((a === 'C' && open(b)) || (b === 'C' && open(a)))) indices.push(i);
  });
  return indices;
}
