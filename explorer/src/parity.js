// Compare the JavaScript engine with the Python engine on cases Python wrote: node parity.js cases.json
const fs = require('fs'), path = require('path');
const root = path.resolve(__dirname, '..', '..');
const E = require(path.join(root, 'library', 'kb', 'tools', 'engine.js'));
const kb = JSON.parse(fs.readFileSync(path.join(root, 'explorer', 'engine.json')));
const cases = JSON.parse(fs.readFileSync(process.argv[2]));
function diff(a, b, p) {
  if (typeof a === 'number' && typeof b === 'number') return Math.abs(a - b) < 1e-9 ? null : p + `: ${a} vs ${b}`;
  if (a === null || b === null || typeof a !== 'object' || typeof b !== 'object') return a === b ? null : p + `: ${JSON.stringify(a)} vs ${JSON.stringify(b)}`;
  if (Array.isArray(a) !== Array.isArray(b)) return p + ': array mismatch';
  for (const k of new Set([...Object.keys(a), ...Object.keys(b)])) {
    if (!(k in a) || !(k in b)) return p + '.' + k + ': missing on ' + (k in a ? 'js' : 'py');
    const d = diff(a[k], b[k], p + '.' + k); if (d) return d;
  }
  return null;
}
let bad = 0;
for (const c of cases) {
  const js = JSON.parse(JSON.stringify(E.breakdown(kb, c.role, c.place, c.degrees, c.holds, c.today)));
  const d = diff(c.out, js, c.role + '@' + c.place);
  if (d) { bad++; if (bad <= 8) console.log(d); }
}
console.log(`${cases.length - bad}/${cases.length} identical`);
process.exit(bad ? 1 : 0);
