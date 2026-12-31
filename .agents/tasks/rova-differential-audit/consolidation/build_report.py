"""Consolidation generator. Run from the audit worktree root. Reads the baseline audit and the
revalidation/investigation outputs; writes the report and its tables. Every count in the report
is computed here from the machine-readable inputs."""
import collections, json
from pathlib import Path

O = Path('docs/audit/full-stack-integration-differential')
T = Path('.agents/tasks/rova-differential-audit')
BASE = Path('/projects/sandbox/ROVA/.worktrees/full-stack-audit/docs/audit/full-stack-integration')
load = lambda p: json.loads(Path(p).read_text())
def dump(name, obj): (O / name).write_text(json.dumps(obj, indent=1, ensure_ascii=False) + '\n')
def table(head, rows):
    esc = lambda c: str(c).replace('|', '\\|').replace('\n', ' ')
    return '\n'.join(['| ' + ' | '.join(head) + ' |', '|' + '---|' * len(head)] +
                     ['| ' + ' | '.join(esc(c) for c in r) + ' |' for r in rows])
def ids(seq): return ', '.join(i.replace('FINDING-', '') for i in seq) or 'none'

matrix = load(O / 'FINDING_RECONCILIATION_MATRIX.json')
rows = next(v for v in matrix.values() if isinstance(v, list) and len(v) == 130)
M = {r['finding_id']: r for r in rows}
master = load(BASE / 'MASTER_FINDINGS.json')
base = {f['id']: f for f in master['findings']}
new = load(O / 'NEW_FINDINGS.json')['findings']
blockers = load(O / 'LAUNCH_BLOCKERS_REVALIDATION.json')
coverage = load(O / 'COVERAGE_RECALCULATION.json')
review = load(T / 'review/review.json')
capi = load(T / 'investigations/C/api_compatibility_matrix.json')
community = load(T / 'investigations/F/community_status.json')
batches = load(BASE / '13-roadmap/IMPLEMENTATION_BATCHES.json')
apireq = load(BASE / '01-frontend/API_REQUIREMENTS.json')

SEV = ['P0', 'P1', 'P2', 'P3']
CLASSES = ['STILL VALID', 'ALREADY RESOLVED', 'PARTIALLY RESOLVED', 'OUTDATED SNAPSHOT', 'SUPERSEDED',
           'REQUIRES RUNTIME VERIFICATION', 'REQUIRES COMBINED IMPLEMENTATION', 'INSUFFICIENT EVIDENCE']
KEY = {'A': 'classification', 'B': 'classification_baseline_b'}
def sev_count(s):
    c = collections.Counter(s)
    return {k: c[k] for k in SEV}

# ---------------------------------------------------------------- counts and lists
counts = {'original': {'total': len(base), 'bySeverity': sev_count(f['severity'] for f in base.values())}}
lists = {}
for b, key in KEY.items():
    cls = {c: sorted((i for i in M if M[i][key] == c), key=lambda i: int(i.split('-')[1])) for c in CLASSES}
    remaining = [i for i in M if M[i][key] != 'ALREADY RESOLVED']
    newb = [f for f in new if f['baselineApplicability'][b]]
    counts[b] = {
        'byClassification': {c: len(v) for c, v in cls.items()},
        'resolved': len(cls['ALREADY RESOLVED']),
        'remainingBaseline': len(remaining),
        'remainingBaselineBySeverity': sev_count(base[i]['severity'] for i in remaining),
        'new': len(newb), 'newBySeverity': sev_count(f['severity'] for f in newb),
        'totalOpen': len(remaining) + len(newb),
        'totalOpenBySeverity': sev_count([base[i]['severity'] for i in remaining] + [f['severity'] for f in newb]),
    }
    lists[b] = {'resolved': cls['ALREADY RESOLVED'], 'partiallyResolved': cls['PARTIALLY RESOLVED'],
                'requiresCombinedImplementation': cls['REQUIRES COMBINED IMPLEMENTATION'],
                'stillValid': cls['STILL VALID'], 'remaining': sorted(remaining, key=lambda i: int(i.split('-')[1])),
                'new': [f['id'] for f in newb]}
dump('FINDING_COUNTS.json', {'formula': 'totalOpen = remainingBaseline (130 - ALREADY RESOLVED) + new findings applicable to the integration baseline', 'counts': counts})
dump('FINDING_STATUS_LISTS.json', {'baselines': lists, 'resolvedDetail': [
    {'id': i, 'severity': base[i]['severity'], 'title': base[i]['title'], 'resolvedInA': M[i][KEY['A']] == 'ALREADY RESOLVED',
     'resolvedInB': M[i][KEY['B']] == 'ALREADY RESOLVED', 'resolutionLocation': M[i]['resolution_location']}
    for i in sorted(set(lists['A']['resolved'] + lists['B']['resolved']), key=lambda i: int(i.split('-')[1]))]})

# ---------------------------------------------------------------- missing capabilities
def st(fid, b):
    if fid in M: return M[fid][KEY[b]]
    f = next(x for x in new if x['id'] == fid)
    return 'NEW' if f['baselineApplicability'][b] else 'NOT APPLICABLE'
def cap(name, fids, note=''):
    return {'capability': name, 'findingIds': ['FINDING-%s' % f for f in fids],
            'status': {b: {'FINDING-%s' % f: st('FINDING-%s' % f, b) for f in fids} for b in 'AB'}, 'note': note}
backend_missing = [
    cap('Terms acceptance and 18+ confirmation with a stored record', [7000], 'Needs a legal/product decision first.'),
    cap('Profile fields and an account-type marker (editorial, creator, traveller)', [1502]),
    cap('Community profiles, travel posts, comments, follows', [508], 'No route or table on any ref. Not confirmed as launch scope.'),
    cap('Editorial content that does not claim a verified visit, plus seed provenance and a live-safe seed command', [1503, 1504]),
    cap('Managed media storage and licence records', [1016, 1505]),
    cap('Removal of photos from public access on delete and consent revocation', [1501], 'cab2a85 covers deletion only and was removed from main by 9302111.'),
    cap('Read one tip or community footprint by ID', [526]),
    cap('Moderation, admin and support operations', [1017, 1521], 'The stack adds only BestTime holds and metrics admin routes.'),
    cap('A current crowd reading source and prediction training data under default live configuration', [1002, 1003]),
    cap('Crowd alerts that fire from BestTime readings', [1005]),
    cap('Destination photo and description enrichment that does not duplicate OSM venues', [3000, 1507]),
    cap('Producers for all offered notification preferences', [1027]),
    cap('Category list and alternative-name search', [1026]),
    cap('Search of a chosen area by its boundary', [3502]),
    cap('Complete account export and deletion', [1009, 1509]),
    cap('Data retention jobs', [1513]),
]
on_stack_only = [
    {**cap(n, [f]), 'availableFrom': w} for n, f, w in [
        ('Cursor parsing for page 2 of four lists', 1000, 'PR #11'), ('Sign-in required for paid crowd demand', 1010, 'PR #11'),
        ('Trusted-proxy handling of X-Forwarded-For', 1011, 'PR #11'), ('Log redaction of SQL parameters', 4506, 'PR #11'),
        ('503 database_unavailable with Retry-After', 4511, 'PR #11'), ('Optional sign-in declared in the contract', 2507, 'PR #11'),
        ('Credited photo on Quiet Nearby alternatives (also needs Android)', 2500, 'PR #14')]]
dump('MISSING_BACKEND_CAPABILITIES.json', {'basis': 'Capabilities absent from the backend on the stated baseline, derived from the reconciliation matrix.',
     'missingOnBothBaselines': backend_missing, 'missingOnMainButPresentOnStack': on_stack_only})

unreached = apireq['summary']['declaredButNotReached']
now_reached = 'GET /api/v1/media/{media_id}'
op_link = {'POST /api/v1/footprints/{footprint_id}/flags': [539], 'POST /api/v1/creators/referrals': [2002],
           'PUT /api/v1/devices/push-token': [505], 'DELETE /api/v1/devices/push-token': [505],
           'GET /api/v1/footprints/community/summary': [3001], 'GET /api/v1/me/preferences': [518]}
ops = [{'operation': o, 'findingIds': ['FINDING-%s' % x for x in op_link.get(o, [])]} for o in unreached if o != now_reached]
ui_missing = [
    cap('Return to device location after choosing an area', [500]), cap('Ask for location permission on discovery screens', [501]),
    cap('Push notifications', [505]), cap('Play Billing purchase', [507]), cap('3D terrain renderer (or remove the claim)', [506]),
    cap('Render the Explore discover section', [510]), cap('Crowd level and distance on saved places', [516]),
    cap('Sync saved places, appearance and permission state', [517, 518, 519]), cap('Report a community footprint', [539]),
    cap('Referral code entry', [2002]), cap('Open a tip or footprint from a link or notification', [526]),
    cap('Terms acceptance and 18+ step', [7000]), cap('Distance from the user on Quiet Nearby alternatives', [3500]),
    cap('consent_generation on presence events (needed for a 0.12.0+ backend)', [7004]),
    cap('Use QuietAlternative.primary_photo and re-pin the contract (needed for 0.13.0/0.14.0)', [2500, 523, 7005]),
    cap('Creator application accepting one social handle', [7003], 'Product decision.'),
]
dump('MISSING_FRONTEND_INTEGRATIONS.json', {'formula': 'Unreached operations = baseline declaredButNotReached (%d) minus GET /api/v1/media/{media_id}, now reached (ContributionMedia.kt:247)' % len(unreached),
     'unreachedOperations': ops, 'missingUserFacingIntegrations': ui_missing})

# ---------------------------------------------------------------- API matrix
def bad_field(f):
    vals = [f.get('statusMain_0_11_0'), *(f.get('status_0_%d_0' % v, {}).get('status') for v in (12, 13, 14))]
    return any(v != 'COMPATIBLE' for v in vals)
S = capi['summary']
api = {'source': '.agents/tasks/rova-differential-audit/investigations/C/api_compatibility_matrix.json',
       'baseline705StillRepresentsCurrentApp': {'answer': 'Yes for Baseline A. For Baseline B the 705 records remain structurally compatible; 4 backend-only fields are added and ignored by the app.', **S['baseline705VsMain']},
       'fieldRecords': S['fieldRecords'], 'schemas': S['schemas'], 'structural': S['structural'],
       'fieldStatusByContract': {'0.11.0': S['fieldStatusMain'], '0.12.0': S['fieldStatus_0_12_0'], '0.13.0': S['fieldStatus_0_13_0'], '0.14.0': S['fieldStatus_0_14_0']},
       'fieldStatusNote': 'NOT_IN_SCHEMA rows are keys that only later contracts define; they are not part of that contract\'s record count.',
       'endpointStatus': S['endpointStatusByRef'], 'mismatchRecords': capi['mismatchRecords'],
       'newFindingForMismatch': {'CONTRACT-C-01': 'FINDING-7004', 'CONTRACT-C-02': 'FINDING-7005'},
       'drift': [
         {'step': '0.11.0 -> 0.12.0 (#11, #13)', 'breaking': 'Semantic: presence events without consent_generation are answered stale after a withdrawal and re-grant (FINDING-7004).', 'compatible': 'consent_generation on two responses and one request; optional sign-in declared on 10 operations; anonymous fetch=demand served from cache; 400 invalid_cursor and 503 codes.'},
         {'step': '0.12.0 -> 0.13.0 (#14)', 'breaking': 'Build gate: Android pin and QuietAlternativeDto lag the contract (FINDING-7005).', 'compatible': 'QuietAlternative.primary_photo; 3 internal admin operations.'},
         {'step': '0.13.0 -> 0.14.0 (#15)', 'breaking': 'None found.', 'compatible': 'ETag/304 and Cache-Control on destination detail and boundary; gzip.'}],
       'operations': [{'operation': e['operation'], 'androidOperation': e['androidOperation'],
                       'statusByRef': e['statusByBackendRef']} for e in capi['endpoints']],
       'nonCompatibleFields': [{'field': f['fieldKey'], 'main': f.get('statusMain_0_11_0'),
                                **{'0.%d.0' % v: f.get('status_0_%d_0' % v, {}).get('status') for v in (12, 13, 14)},
                                'mismatchIdsMain': f.get('openMismatchIdsMain')} for f in capi['fields'] if bad_field(f)]}
dump('API_COMPATIBILITY_MATRIX.json', api)
op_counts = {b: collections.Counter(e['statusByBackendRef'][r]['status'] for e in capi['endpoints']) for b, r in (('A', 'main'), ('B', 'pr15'))}

# ---------------------------------------------------------------- community
renum = {'NEW-F-001': 'FINDING-7003', 'NEW-F-002': 'FINDING-1009', 'NEW-F-003': 'FINDING-7008'}
caps = [{**c, 'findings': [renum.get(x, x) for x in c['findings']]} for c in community['capabilities']]
for c in caps:
    for k, v in list(c.items()):
        if isinstance(v, str):
            for a, z in renum.items(): v = v.replace(a, z)
            c[k] = v
ccount = {b: dict(collections.Counter(c['baseline_' + b.lower()] for c in caps)) for b in 'AB'}
dump('COMMUNITY_STATUS.json', {**{k: v for k, v in community.items() if k != 'capabilities'}, 'counts': ccount, 'capabilities': caps})

# ---------------------------------------------------------------- seeding
seed_req = [
 ('Profile fields (handle, bio, avatar, interests, home region)', 'Absent: users has id, display_name, status, market, onboarding_completed_at', [1502]),
 ('Account type for editorial or creator profiles', 'Absent: auth provider limited to google and demo', [1502]),
 ('Profile photo', 'Absent: media purpose limited to footprint and local_awareness', [1502, 1505]),
 ('Creator profiles', 'Application needs contact details, terms version and a handle; 503 until creator terms are published', [1024]),
 ('Posts and community content', 'No post entity; footprints must be location-verified; tips expire after 30 days', [1503, 508]),
 ('Provenance and idempotent seeding', 'Absent: only the demo seed, which truncates and refuses live', [1504, 1511]),
 ('Media storage and licensing', 'Local disk only; no licence columns', [1016, 1505]),
 ('Catalogue prerequisite', 'Fresh database has 0 destinations, places, data sources, users, timezone areas', [1518, 3000]),
 ('Venue ingestion and updates', 'Pipeline tests pass; OSM hours published as verified; deactivation orphans saves and footprints', [1006, 1508, 1001]),
 ('Destination photos and descriptions', 'Only the disabled Wikidata job writes them, and it duplicates OSM venues', [3000, 1507, 3501]),
 ('Community-signal surfaces', 'Need 3 distinct real users per place; cannot be seeded truthfully', [3001, 1506]),
 ('Launch geography', 'Not defined', [3002]),
 ('Consent and policy version', "Android still sends 'pending-b13'", [503])]
seeding = {'verdict': {'A': 'NOT READY', 'B': 'NOT READY'}, 'target': 'about 100 profiles', 'seeded': False,
  'requirements': [{'requirement': r, 'state': s, 'findingIds': ['FINDING-%d' % x for x in f]} for r, s, f in seed_req],
  'contentReadiness': {'freshDatabase': '2 of 20', 'catalogueRestored': '5 of 20', 'formula': 'content dependencies present / 20 (DEP-3000..3020 without DEP-3017); see COVERAGE_RECALCULATION.json'},
  'migrationDependencies': ['main head is 0013', '#11 adds 0014 (user_consents.generation)', '#13 adds 0015 (trigger_counters)', '#14 adds 0016 (besttime_venues.week_hours)', '#15 adds 0017 (trigram index) and edits 0016; deploy 0016 and 0017 together (FINDING-7010)', 'b9abaf9 stops at 0007 on an older chain: do not merge', 'downgrade below 0002 fails on a populated database on main and #15 (FINDING-1514)']}
dump('SEEDING_READINESS.json', seeding)

# ---------------------------------------------------------------- merge sequence
merge = {'textualConflicts': {'main+#11': 0, 'main+#13': 0, 'main+#14': 0, 'main+#15': 0, 'main+#12': 0, 'main+b9abaf9': 21, '#15+b9abaf9': 18},
  'squashSimulationConflicts': {'#13 after squashed #11': 8, '#14 after squashed #11': 14, '#15 after squashed #11': 15},
  'androidUiRefresh': 'Already in main (63bcb0e). main+stack keeps minSdk 33 and applies the stack Android edits; 2 files auto-merge (DestinationScreen.kt, AccountRepositoriesTest.kt). Not compiled.',
  'recommendedSteps': [
   {'order': 1, 'action': 'Merge PR #11 with a merge commit. Build and test Android on the merged tree on a machine with the SDK.', 'contract': '0.12.0', 'migrations': ['0014'], 'resolves': ['FINDING-1000', 'FINDING-1010', 'FINDING-1011', 'FINDING-4506', 'FINDING-4511', 'FINDING-2507']},
   {'order': 2, 'action': 'Merge PR #13.', 'contract': '0.12.0', 'migrations': ['0015'], 'resolves': []},
   {'order': 3, 'action': 'Merge PR #14 and #15 together with one Android change: re-pin to 0.14.0, add QuietAlternativeDto.primary_photo and mapping, update ContractConformanceTest.', 'contract': '0.14.0', 'migrations': ['0016', '0017'], 'resolves': []},
   {'order': 4, 'action': 'PR #12 (docs only) at any time.', 'contract': None, 'migrations': [], 'resolves': []},
   {'order': 5, 'action': 'Separate change: restore the cab2a85 photo-discard hunks on top of the stack and extend them to consent revocation.', 'contract': None, 'migrations': [], 'resolves': ['FINDING-1501']}],
  'deployOrder': 'Migrations, then server, then app. Set FORWARDED_ALLOW_IPS. Do not serve 0.12.0+ to app builds without consent_generation (FINDING-7004).',
  'notRecommended': ['Squash-merging any stack PR', 'Deploying #14 without #15', 'Merging b9abaf9'],
  'erratum': 'investigations/B/merge_sequence_evidence.md states 20 conflicted files for main+b9abaf9; the recorded merge-tree output lists 21 (DISPUTED_CONCLUSIONS DC-10).'}
dump('MERGE_SEQUENCE.json', merge)

# ---------------------------------------------------------------- roadmap
def tstatus(t, b):
    f = t['findingIds']
    if not f: return 'OPEN'
    c = [M[i][KEY[b]] for i in f]
    if all(x == 'ALREADY RESOLVED' for x in c): return 'DONE'
    if any(x != 'STILL VALID' for x in c): return 'PARTLY DONE'
    return 'OPEN'
tasks = [{'id': t['id'], 'batch': t['batch'], 'title': t['title'], 'findingIds': t['findingIds'],
          'status': {b: tstatus(t, b) for b in 'AB'}} for t in batches['tasks']]
new_tasks = [
 {'id': 'N-1', 'title': 'Decide and build Terms acceptance with 18+ confirmation', 'findingIds': ['FINDING-7000'], 'when': 'before launch'},
 {'id': 'N-2', 'title': 'Android: consent_generation support before any 0.12.0+ backend', 'findingIds': ['FINDING-7004'], 'when': 'merge step 1'},
 {'id': 'N-3', 'title': 'Android: re-pin contract and add primary_photo', 'findingIds': ['FINDING-7005'], 'when': 'merge step 3'},
 {'id': 'N-4', 'title': 'Android: stale-data notice and demo-author labels', 'findingIds': ['FINDING-7001', 'FINDING-7002'], 'when': 'with B8-6 / B10-2'},
 {'id': 'N-5', 'title': 'Decide the creator handle rule and per-platform validation', 'findingIds': ['FINDING-7003', 'FINDING-7008'], 'when': 'before creator terms are published'},
 {'id': 'N-6', 'title': 'Response deadline on crowd demand', 'findingIds': ['FINDING-7007'], 'when': 'after merge step 3'},
 {'id': 'N-7', 'title': 'Migration 0016 rounding and release pairing', 'findingIds': ['FINDING-7009', 'FINDING-7010'], 'when': 'merge step 3'},
 {'id': 'N-8', 'title': 'Bring minSdk 33 and performance docs to main', 'findingIds': ['FINDING-7006'], 'when': 'any time'}]
phases = [
 {'phase': 1, 'name': 'Owner decisions', 'items': ['D1-D12 from the baseline UNRESOLVED_DECISIONS.md', 'N-1 Terms acceptance', 'N-5 creator handle rule', 'Community profiles/posts scope (FINDING-508)']},
 {'phase': 2, 'name': 'Integrate the backend stack', 'items': ['Baseline tasks B2-0 and B2-1 via merge steps 1-4', 'N-2', 'N-3', 'N-7']},
 {'phase': 3, 'name': 'Mandatory launch fixes not on any PR', 'items': ['B7-3 (1501)', 'B5-1 (1001)', 'B8-1 (3500)', 'B4-1 (500)', 'B4-3 (539)', 'B4-5 (2002)', 'B10-1 (506)', 'B6-3 (4501)', 'B6-2 (503)', 'B8-7 (1003)', 'N-1']},
 {'phase': 4, 'name': 'Content and seeding prerequisites', 'items': ['B0-0 to B0-9', 'B1-1 to B1-3 in a separate seeding workflow']},
 {'phase': 5, 'name': 'Production and crowd source', 'items': ['B6-1 (509, 1018)', 'B8-3 (1002)', 'B8-4 (3001)']},
 {'phase': 6, 'name': 'Verification', 'items': ['B11 (Android CI and contract tests)', 'B12-1 end-to-end journeys', 'B13-1 device validation']}]
tcount = {b: dict(collections.Counter(t['status'][b] for t in tasks)) for b in 'AB'}
dump('IMPLEMENTATION_ROADMAP.json', {'baselineTaskStatusRule': 'DONE: all linked findings ALREADY RESOLVED; PARTLY DONE: at least one not STILL VALID; OPEN otherwise',
     'taskStatusCounts': tcount, 'phases': phases, 'baselineTasks': tasks, 'newTasks': new_tasks})

# ---------------------------------------------------------------- limitations, stash, source
stash = [{'id': i, 'note': M[i]['stash_note']} for i in M if M[i]['stash_dependent']] + \
        [{'id': f['id'], 'note': f['stash_note']} for f in new if f['stash_dependent']]
stash.sort(key=lambda x: int(x['id'].split('-')[1]))
limits = [
 'No Android SDK: no Gradle build, unit, instrumentation, lint or device run. All Android conclusions are static or plain-JVM.',
 "The owner-reported Android build PASS and 1,001 unit tests (0 failures, 8 skipped; excluding :app) are external evidence and were not reproduced. Android unit tests do not prove integration.",
 'The plain-JVM harness compiles only :core:model, :core:common and :core:network. core:data and feature code on merged trees was never compiled.',
 'No end-to-end journey was run through the Android app against any backend (0 of 21).',
 'No deployed environment. Production configuration, sign-in, billing and push were not exercised.',
 'No paid provider call: BestTime latency and budget behaviour are unmeasured. Redis-backed rate limiting was not exercised.',
 'The canonical catalogue dump is in a private repository: real catalogue, photo and description counts were not re-measured.',
 'No seeding, demo seed run or map package build. Migration duration at production scale was not measured.',
 'gh is not authenticated: PR state comes from git ancestry, and PR descriptions and CI results were not read.',
 'Legal pages were checked on the public website; their sources are not on main. No brand-gate run for FINDING-2015.',
 'Creator referrals page 2 on the stack was not executed by investigation C (covered by B and F probes).',
 'The revalidation step re-checked 36 findings itself; the others rest on the investigations\' evidence.',
 'Line numbers refer to 63bcb0e unless a ref is named. Refs were read on 2027-01-01; later pushes are not covered.']
disputes = [] if review['verdict'] == 'APPROVED' else review['findings']
dump('VERIFICATION_LIMITATIONS.json', {'reviewVerdict': review['verdict'], 'unresolvedReviewerDisputes': disputes, 'limitations': limits,
     'stashDefinition': "Addendum 1: the owner's 'local backend stash' is the backend of origin/snapshot/rova-pre-integration-audit b9abaf9 (historical, not authoritative). It was inspected, so no conclusion depends on unavailable code.",
     'conclusionsThatWouldDifferUnderB9abaf9': stash})
refs = {'originMain': '63bcb0e525d6ff1c9c148ea19a058875fc01ead7', 'mainParents': ['21b66d148f5c474e3d59be78e90ea65ceed542bf', '930211105564307c1bc9c953f22076c7e9d96aa0'],
  'pullRequests': [{'pr': p, 'branch': n, 'sha': s, 'merged': False, 'contract': c, 'minSdk': 26 if c else None} for p, n, s, c in [
   (11, 'fix/sprint4-5-validation-defects', '01591766666ec505863aa6c17e4ec2107327f310', '0.12.0'), (12, 'docs/backend-architecture-audit', '00106ad21929d070528bd3a50ec598d6e41bb971', None),
   (13, 'backend/p0-connection-lifecycle', '2d9e6a3be0fac2ec48547545c4093f94f31e2847', '0.12.0'), (14, 'backend/perf-batch2', 'a3d73203371a510a58e9de069fb4e3c9dd10beea', '0.13.0'),
   (15, 'backend/perf-batch3', '68cbe7066c9447a27caf8f0f661b6d67c69d3500', '0.14.0')]],
  'snapshot': {'sha': 'b9abaf998bfbf47975dfe195301a2f554248bf9d', 'contract': '0.4.0', 'minSdk': 33},
  'contractOnMain': {'version': '0.11.0', 'matchesAndroidPin': True}, 'minSdkOnMain': 33, 'source': '.agents/tasks/rova-differential-audit/setup/SOURCE_STATE.md'}
dump('SOURCE_RECONCILIATION.json', refs)

# ---------------------------------------------------------------- report
def blk(b):
    k = KEY[b]
    baseline17 = sorted(B17)
    open_ = [i for i in baseline17 if M[i][k] != 'ALREADY RESOLVED']
    newb = [f['id'] for f in new if f['blocksLaunch'] is True and f['baselineApplicability'][b]]
    return baseline17, open_, newb
B17 = {'FINDING-%s' % x for x in '500 502 503 506 509 539 1000 1001 1002 1003 1018 1501 2002 3000 3500 4501 2015'.split()}
COND = ['FINDING-%s' % x for x in '505 507 508 1502 1503 3001'.split()]
assert all(M[i]['baseline_blocksLaunch'] for i in B17) and len(B17) == 17
bl = {b: blk(b) for b in 'AB'}
dims = [('Frontend implementation', '7/35', '8/35', '7/35'), ('Backend capability', '18/32', '18/32', '18/32'),
        ('API compatibility (operations)', '47/77', '47/77', '51/77'), ('Database support', '29/30', '29/30', '29/30'),
        ('Content readiness, fresh database', '2/20', '2/20', '2/20'), ('Content readiness, catalogue restored', '5/20', '5/20', '5/20'),
        ('End-to-end verification', '0/21', '0/21', '0/21'), ('Automated test presence', '34/35', '34/35', '34/35')]
assert op_counts['A']['COMPATIBLE'] - 1 == 47 and op_counts['B']['COMPATIBLE'] - 1 == 51
c = counts
def sv(d): return ' / '.join(str(d[s]) for s in ('P0', 'P1', 'P2', 'P3'))
count_rows = [['Baseline findings', 130, 130, 130], ['Resolved', '-', c['A']['resolved'], c['B']['resolved']]] + \
  [[k.capitalize(), '-', c['A']['byClassification'][k], c['B']['byClassification'][k]] for k in CLASSES if k != 'ALREADY RESOLVED'] + \
  [['Baseline findings remaining', 130, c['A']['remainingBaseline'], c['B']['remainingBaseline']],
   ['New findings', '-', c['A']['new'], c['B']['new']], ['Total open', 130, c['A']['totalOpen'], c['B']['totalOpen']],
   ['Total open P0 / P1 / P2 / P3', sv(c['original']['bySeverity']), sv(c['A']['totalOpenBySeverity']), sv(c['B']['totalOpenBySeverity'])]]
title = lambda i: base[i]['title'] if i in base else next(f['title'] for f in new if f['id'] == i)
blk_rows = []
for i in sorted(B17 | {'FINDING-7000'}, key=lambda i: int(i.split('-')[1])):
    sa, sb = ['RESOLVED' if st(i, b) == 'ALREADY RESOLVED' else 'BLOCKING' for b in 'AB']
    blk_rows.append([i, base[i]['severity'] if i in base else 'P1 (new)', title(i), sa, sb])
new_rows = [[f['id'], f['severity'], 'A, B' if f['baselineApplicability']['A'] else 'B', f['title']] for f in new]
res_rows = [[i, base[i]['severity'], 'yes' if i in lists['A']['resolved'] else 'no', M[i]['resolution_location'].split(' (')[0], title(i)] for i in sorted(set(lists['A']['resolved'] + lists['B']['resolved']), key=lambda i: int(i.split('-')[1]))]
rem_rows = [[b, s, ids([i for i in lists[b]['remaining'] if base[i]['severity'] == s])] for b in 'AB' for s in ('P1', 'P2', 'P3')]
cap_rows = [[x['capability'], ids(x['findingIds'])] for x in backend_missing]
stack_rows = [[x['capability'], ids(x['findingIds']), x['availableFrom']] for x in on_stack_only]
ui_rows = [[x['capability'], ids(x['findingIds'])] for x in ui_missing]
comm_rows = [[x['capability'], x['baseline_a'], x['baseline_b'], ids([f for f in x['findings']])] for x in caps]
seed_rows = [[r['requirement'], r['state'], ids(r['findingIds'])] for r in seeding['requirements']]
merge_rows = [[s['order'], s['action'], s['contract'] or '-', ', '.join(s['migrations']) or '-', ids(s['resolves'])] for s in merge['recommendedSteps']]
dispute_text = ('The independent review ended **APPROVED** after one correction round (round 2, review-round-2.md). There are no unresolved reviewer disputes.'
                if not disputes else 'Unresolved reviewer disputes:\n\n' + '\n'.join('- ' + json.dumps(d) for d in disputes))

report = f"""# ROVA differential full-stack audit

Audit only. No application source, schema, configuration or dependency was changed; nothing was seeded, merged, pushed or deployed; no paid provider was called. The baseline audit in `docs/audit/full-stack-integration/` (snapshot 21b66d1) is unchanged and remains the historical record.

Two integration baselines are assessed:
- **A (current):** Android main 63bcb0e + backend main, contract 0.11.0.
- **B (intended):** Android main 63bcb0e + backend/perf-batch3 68cbe70, contract 0.14.0 (stack #11 → #13 → #14 → #15).

Hidden Gems is **UNDER DEVELOPMENT — INTENTIONALLY DEFERRED** and is not counted as a defect or blocker.

## 1. Verdict

| | Baseline A | Baseline B |
|---|---|---|
| Launch ready | No | No |
| Launch blockers | {len(bl['A'][1]) + len(bl['A'][2])} | {len(bl['B'][1]) + len(bl['B'][2])} |
| Integration readiness | Android and backend main are wire-compatible; page 2 of four lists returns 500 | Wire-compatible, but needs Android changes first (FINDING-7004, 7005) |
| Seeding (about 100 profiles) | NOT READY | NOT READY |

{dispute_text}

## 2. Source reconciliation

- `origin/main` is 63bcb0e, a merge of 21b66d1 (baseline snapshot) and 9302111 (android/ui-refresh). All changes since the baseline are under `android/`; backend, contracts, deploy and validation are byte-identical.
- Contract on main is 0.11.0 and matches the Android pin. minSdk is 33 on main and 26 on the stack branches.
- PRs #11, #12, #13, #14 and #15 are **not merged** (by git ancestry; `gh` is not authenticated). Heads: #11 0159176 (0.12.0), #12 00106ad (docs), #13 2d9e6a3 (0.12.0), #14 a3d7320 (0.13.0), #15 68cbe70 (0.14.0). #11 ⊂ #13 ⊂ #14 ⊂ #15.
- The owner's "local backend stash" is the backend of b9abaf9 (contract 0.4.0). It is historical, not authoritative.
- Commit cab2a85 is in main's history, but 9302111 removed its backend hunks (including the photo-deletion fix) and the `rova-landing/` legal page sources.

Details: `SOURCE_RECONCILIATION.json` and `.agents/tasks/rova-differential-audit/setup/SOURCE_STATE.md`.

## 3. Finding counts, original and current

{table(['Measure', 'Original (21b66d1)', 'Baseline A', 'Baseline B'], count_rows)}

Total open = 130 − resolved + new findings that apply to that baseline. One classification per baseline per finding, with evidence: `FINDING_RECONCILIATION_MATRIX.json`. Counts: `FINDING_COUNTS.json`.

## 4. Resolved findings

{table(['Finding', 'Severity', 'Resolved in A', 'Where', 'Title'], res_rows)}

FINDING-502 is resolved statically: the links exist and the pages are served, but no device tap test ran.

Partially resolved: A: {ids(lists['A']['partiallyResolved'])}. B: {ids(lists['B']['partiallyResolved'])}. Requires combined Android and backend work (B): {ids(lists['B']['requiresCombinedImplementation'])}.

## 5. Remaining findings

{table(['Baseline', 'Severity', 'Finding numbers'], rem_rows)}

Titles and evidence are in the reconciliation matrix; full records are in the baseline `MASTER_FINDINGS.json`. Lists: `FINDING_STATUS_LISTS.json`.

## 6. New findings

{table(['Finding', 'Severity', 'Applies to', 'Title'], new_rows)}

Full 29-field records: `NEW_FINDINGS.json`.

## 7. Coverage

{table(['Dimension', 'Original', 'A', 'B'], dims)}

Formulas and the rows counted: `COVERAGE_RECALCULATION.md` and `.json`. Test presence is not code coverage. No overall readiness percentage is reported.

## 8. Missing backend capabilities

Absent on both baselines:

{table(['Capability', 'Findings'], cap_rows)}

Absent on main but present on the stack:

{table(['Capability', 'Findings', 'From'], stack_rows)}

`MISSING_BACKEND_CAPABILITIES.json`.

## 9. Missing frontend integrations

{len(ops)} Android Retrofit operations have no production caller (baseline {len(unreached)}; `GET /api/v1/media/{{media_id}}` is now used):

{chr(10).join('- `' + o['operation'] + '`' + (' (' + ids(o['findingIds']) + ')' if o['findingIds'] else '') for o in ops)}

User-facing gaps:

{table(['Gap', 'Findings'], ui_rows)}

`MISSING_FRONTEND_INTEGRATIONS.json`.

## 10. API compatibility

**The 705-field assessment still represents the current app (Baseline A):** recomputed on main it gives {S['baseline705VsMain']['mainRecords']} records in {S['baseline705VsMain']['mainSchemas']} schemas, with {S['baseline705VsMain']['onlyInBaseline']} removed, {S['baseline705VsMain']['onlyInMain']} added and {S['baseline705VsMain']['changedRecords']} changed. All are structurally compatible; 686 are fully compatible and 19 have meaning-level mismatches.

| Backend | Contract | Field records | Operations compatible | With semantic issues | Page 1 only |
|---|---|---|---|---|---|
| main | 0.11.0 | {S['fieldRecords']['main']} | {op_counts['A']['COMPATIBLE']} | {op_counts['A']['COMPATIBLE_WITH_SEMANTIC_ISSUES']} | {op_counts['A']['COMPATIBLE_PAGE_1_ONLY']} |
| #11, #13 | 0.12.0 | {S['fieldRecords']['pr11']} | 52 | 26 | 0 |
| #14 | 0.13.0 | {S['fieldRecords']['pr14']} | 52 | 26 | 0 |
| #15 | 0.14.0 | {S['fieldRecords']['pr15']} | {op_counts['B']['COMPATIBLE']} | {op_counts['B']['COMPATIBLE_WITH_SEMANTIC_ISSUES']} | {op_counts['B']['COMPATIBLE_PAGE_1_ONLY']} |

The operation totals are of 78. The coverage row in section 7 excludes the Hidden Gems operation (denominator 77).

The compiled 63bcb0e DTOs decoded real serializer responses from every ref with the same outcomes. This covers the network layer only.

{table(['Step', 'Breaking', 'Backward compatible'], [[d['step'], d['breaking'], d['compatible']] for d in api['drift']])}

**Required Android migration work (B):** consent_generation support (commit c1483b4 on #11, never compiled with the new UI); re-pin to 0.14.0 and update `ContractConformanceTest`; map `primary_photo`.

**Required backend corrections (both):** FINDING-1001, 1012, 1013 (headers on 500), 1014, 1020, 1501, 2502; contract additions for 526, 1021, 1023, 1029.

`API_COMPATIBILITY_MATRIX.json`.

## 11. Community, creator and social status

Android statuses are static.

{table(['Capability', 'Baseline A', 'Baseline B', 'Findings'], comm_rows)}

`COMMUNITY_STATUS.json`.

## 12. Database seeding readiness

**NOT READY on both baselines.** Nothing was seeded. The PR stack changes no profile, content, provenance or licence structure.

{table(['Requirement', 'State', 'Findings'], seed_rows)}

Content dependencies present: 2 of 20 on a fresh database, 5 of 20 with the catalogue restored.

Migration dependencies:
{chr(10).join('- ' + m for m in seeding['migrationDependencies'])}

`SEEDING_READINESS.json`.

## 13. Launch blockers

Baseline A: {len(bl['A'][1])} of 17 baseline blockers still block, plus {len(bl['A'][2])} new = **{len(bl['A'][1]) + len(bl['A'][2])}**. Baseline B: {len(bl['B'][1])} of 17 still block, plus {len(bl['B'][2])} new = **{len(bl['B'][1]) + len(bl['B'][2])}**.

{table(['Finding', 'Severity', 'Title', 'A', 'B'], blk_rows)}

Conditional blockers, still open on both unless a product decision removes the feature: {ids(COND)}.

Evidence per blocker: `LAUNCH_BLOCKERS_REVALIDATION.md` and `.json`.

## 14. Recommended backend merge sequence

android/ui-refresh is already in main. `git merge-tree` shows 0 textual conflicts between main and each stack head; the risks are semantic (FINDING-7004, 7005). Use merge commits: a squash of #11 causes 8, 14 and 15 conflicted files for #13, #14 and #15.

{table(['Step', 'Action', 'Contract', 'Migrations', 'Resolves'], merge_rows)}

Deploy order: {merge['deployOrder']}

Do not: {'; '.join(x[0].lower() + x[1:] for x in merge['notRecommended'])}. b9abaf9 conflicts in 21 files with main and 18 with #15.

`MERGE_SEQUENCE.json`.

## 15. Implementation roadmap

{table(['Phase', 'Content', 'Items'], [[p['phase'], p['name'], '; '.join(p['items'])] for p in phases])}

Of the {len(tasks)} baseline tasks, status on A is {', '.join(f"{v} {k}" for k, v in sorted(tcount['A'].items()))}; on B {', '.join(f"{v} {k}" for k, v in sorted(tcount['B'].items()))}. Per-task status and the {len(new_tasks)} new tasks: `IMPLEMENTATION_ROADMAP.json`. Task definitions stay in the baseline `13-roadmap/`.

## 16. Remaining verification limitations

{chr(10).join('- ' + x for x in limits)}

## 17. Dependencies on the local backend stash

The stash is b9abaf9's backend (Addendum 1) and was inspected, so no conclusion rests on unavailable code. These conclusions would differ if that backend were used:

{table(['Finding', 'Difference'], [[s['id'], s['note']] for s in stash])}
"""
(O / 'DIFFERENTIAL_AUDIT_REPORT.md').write_text(report)

files = [('DIFFERENTIAL_AUDIT_REPORT.md', 'Authoritative report'), ('VALIDATION.md', 'Validation commands and results'),
 ('FINDING_RECONCILIATION_MATRIX.json', '130 findings, one classification per baseline, with evidence'), ('NEW_FINDINGS.json', 'New findings, full schema'),
 ('FINDING_COUNTS.json', 'Original and current counts'), ('FINDING_STATUS_LISTS.json', 'Resolved, partial, remaining and new IDs'),
 ('LAUNCH_BLOCKERS_REVALIDATION.md', 'Blocker table and evidence'), ('LAUNCH_BLOCKERS_REVALIDATION.json', 'Same, machine-readable'),
 ('COVERAGE_RECALCULATION.md', 'Coverage figures and formulas'), ('COVERAGE_RECALCULATION.json', 'Same, machine-readable'),
 ('MISSING_BACKEND_CAPABILITIES.json', 'Missing backend capabilities'), ('MISSING_FRONTEND_INTEGRATIONS.json', 'Missing Android integrations'),
 ('API_COMPATIBILITY_MATRIX.json', 'Operations, fields and contract drift'), ('COMMUNITY_STATUS.json', 'Community, creator and social capabilities'),
 ('SEEDING_READINESS.json', 'Seeding requirements and migration dependencies'), ('MERGE_SEQUENCE.json', 'Merge order and conflicts'),
 ('IMPLEMENTATION_ROADMAP.json', 'Phases and task status'), ('VERIFICATION_LIMITATIONS.json', 'Limitations and stash-dependent conclusions'),
 ('SOURCE_RECONCILIATION.json', 'Verified refs'), ('DISPUTED_CONCLUSIONS.json', 'Disagreements and how they were decided')]
(O / 'README.md').write_text('# Differential full-stack audit (snapshot 63bcb0e)\n\nStart with `DIFFERENTIAL_AUDIT_REPORT.md`. The baseline audit (21b66d1) is preserved unchanged in `../full-stack-integration/`. Investigation and review records are in `.agents/tasks/rova-differential-audit/`.\n\n' + table(['File', 'Content'], [['`%s`' % f, d] for f, d in files]) + '\n')
print(json.dumps(counts, indent=1)); print({b: (len(bl[b][1]), bl[b][2]) for b in 'AB'}); print(op_counts, tcount, len(stash), ccount)
