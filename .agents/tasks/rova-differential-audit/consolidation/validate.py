"""Final validation. Run from the audit worktree root."""
import collections, json, re
from pathlib import Path
O = Path('docs/audit/full-stack-integration-differential'); T = Path('.agents/tasks/rova-differential-audit')
BASE = Path('/projects/sandbox/ROVA/.worktrees/full-stack-audit/docs/audit/full-stack-integration')
load = lambda p: json.loads(Path(p).read_text())
fails = []
def check(name, ok, detail=''):
    print(('PASS ' if ok else 'FAIL ') + name + (' : ' + detail if detail else '')); ok or fails.append(name)

for root in (O, T):
    fs = sorted(root.rglob('*.json')); bad = []
    for f in fs:
        try: load(f)
        except Exception as e: bad.append(str(f))
    check('JSON parses under %s' % root, not bad, '%d files, %d bad %s' % (len(fs), len(bad), bad[:3]))
    jl = sorted(root.rglob('*.jsonl')); badl = [str(f) for f in jl for l in f.read_text().splitlines() if l.strip() and not l.lstrip().startswith('{')]
    check('JSONL lines are objects under %s' % root, not badl, '%d files' % len(jl))

master = load(BASE / 'MASTER_FINDINGS.json')
canon = [f['id'] for f in master['findings']]
dups = {d['id'] if isinstance(d, dict) else d for d in master['duplicates']}
new = load(O / 'NEW_FINDINGS.json')['findings']
known = set(canon) | dups | {f['id'] for f in new}
refs = collections.Counter(x for f in O.iterdir() for x in re.findall(r'FINDING-\d+', f.read_text()))
check('finding IDs referenced in OUT exist', not set(refs) - known, '%d distinct IDs, unknown %s' % (len(refs), sorted(set(refs) - known)))

m = load(O / 'FINDING_RECONCILIATION_MATRIX.json'); rows = next(v for v in m.values() if isinstance(v, list) and len(v) == 130)
ids = [r['finding_id'] for r in rows]
check('matrix: 130 unique IDs equal to baseline canonical IDs', len(ids) == len(set(ids)) == 130 and set(ids) == set(canon))
C = {'STILL VALID','ALREADY RESOLVED','PARTIALLY RESOLVED','OUTDATED SNAPSHOT','SUPERSEDED','REQUIRES RUNTIME VERIFICATION','REQUIRES COMBINED IMPLEMENTATION','INSUFFICIENT EVIDENCE'}
for k in ('classification', 'classification_baseline_b'):
    check('matrix: exactly one of 8 classes (%s)' % k, all(isinstance(r[k], str) and r[k] in C for r in rows), str(dict(collections.Counter(r[k] for r in rows))))
check('matrix: every entry has evidence', all(r['evidence'] for r in rows))
check('new findings: 29+ fields, unique IDs, no collision', all(len(f) >= 29 for f in new) and len({f['id'] for f in new}) == len(new) and not {f['id'] for f in new} & (set(canon) | dups), '%d new' % len(new))

# counts: Markdown against machine-readable files
rep = (O / 'DIFFERENTIAL_AUDIT_REPORT.md').read_text()
def cells(label):
    line = next(l for l in rep.splitlines() if l.startswith('| %s |' % label))
    return [c.strip() for c in line.strip('|').split('|')][1:]
for k, label in (('classification', 'A'), ('classification_baseline_b', 'B')):
    col = 1 if label == 'A' else 2
    cnt = collections.Counter(r[k] for r in rows)
    newn = sum(f['baselineApplicability'][label] for f in new)
    exp = {'Resolved': cnt['ALREADY RESOLVED'], 'Still valid': cnt['STILL VALID'], 'Partially resolved': cnt['PARTIALLY RESOLVED'],
           'Requires combined implementation': cnt['REQUIRES COMBINED IMPLEMENTATION'], 'Baseline findings remaining': 130 - cnt['ALREADY RESOLVED'],
           'New findings': newn, 'Total open': 130 - cnt['ALREADY RESOLVED'] + newn}
    got = {n: int(cells(n)[col]) for n in exp}
    check('report section 3 counts, baseline %s' % label, got == exp, str(got))
    sev = collections.Counter([r['baseline_severity'] for r in rows if r[k] != 'ALREADY RESOLVED'] + [f['severity'] for f in new if f['baselineApplicability'][label]])
    check('report severity row, baseline %s' % label, cells('Total open P0 / P1 / P2 / P3')[col] == ' / '.join(str(sev[s]) for s in ('P0','P1','P2','P3')))
lb = load(O / 'LAUNCH_BLOCKERS_REVALIDATION.json'); s = lb['summary']
lbmd = (O / 'LAUNCH_BLOCKERS_REVALIDATION.md').read_text()
a, b = s['baselineA'], s['baselineB']
check('blocker JSON summary matches its list', len(lb['blockers']) == 17 and len(lb['conditional']) == 6)
check('blocker MD totals match JSON', '| Current launch blockers | **%d** | **%d** |' % (a['currentTotal'], b['currentTotal']) in lbmd and '| Baseline blockers still blocking | %d of 17 | %d of 17 |' % (a['stillBlocking'], b['stillBlocking']) in lbmd)
check('report blocker totals match JSON', cells('Launch blockers') == [str(a['currentTotal']), str(b['currentTotal'])])
M = {r['finding_id']: r for r in rows}
for k, key in (('A', 'classification'), ('B', 'classification_baseline_b')):
    still = sum(M[x['finding_id'] if 'finding_id' in x else x['id']][key] != 'ALREADY RESOLVED' for x in lb['blockers'])
    check('blockers still blocking recomputed from matrix, baseline %s' % k, still == s['baseline' + k]['stillBlocking'], str(still))
cov = load(O / 'COVERAGE_RECALCULATION.json'); covmd = (O / 'COVERAGE_RECALCULATION.md').read_text()
for d in cov['dimensions']:
    if 'numerator' not in d['baseline_a']:
        check('coverage "%s": formula present (record counts, not a ratio)' % d['dimension'], bool(d.get('formula'))); continue
    vals = [d[x] for x in ('baseline_21b66d1', 'baseline_a', 'baseline_b')]
    fr = ['%d of %d' % (v['numerator'], v['denominator']) for v in vals]
    line = next(l for l in covmd.splitlines() if l.startswith('| %s' % d['dimension']))
    short = [x.replace(' of ', '/') for x in fr]
    check('coverage "%s": formula, MD and report agree' % d['dimension'], bool(d.get('formula')) and all(x in line for x in fr) and any(l.endswith('| ' + ' | '.join(short) + ' |') for l in rep.splitlines()), ' '.join(short))
missing = [n for n in re.findall(r'^\| `([^`]+)` \|', (O / 'README.md').read_text(), re.M) if n != 'VALIDATION.md' and not (O / n).exists()]
check('README lists only existing files', not missing, str(missing))
print('RESULT:', 'PASS' if not fails else 'FAIL %s' % fails); raise SystemExit(bool(fails))
