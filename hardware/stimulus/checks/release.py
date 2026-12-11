#!/usr/bin/env python3
"""The money gate: copy the fab files for revision REV into fab/REV/ only when it is safe to order them.

  release.py REV FILE...     e.g. release.py v1.1.0 out/board-gerbers.zip out/board-bom.csv out/board-cpl.csv

Refuses (exit 1, every reason listed) unless:
  - the git working tree is clean, so the files are exactly a commit;
  - checks/last_run.json passed (none failed or skipped; a check marked "advisory" in checks.json may fail, it is listed), nothing but notes (*.md) changed since the commit it
    ran at, and every checked file still has the hash it was checked with;
  - checks/drift.py reports no hand edits waiting to be folded into the generator;
  - the latest round in AUDIT.md (the highest round number, wherever it sits in the file) names a commit after which only
    notes (*.md), check scripts and reviewers' audit folders changed, and has no open BLOCKER or BUG;
  - every release input has a matching hash in a passing check and a unique output name;
  - REV is not already used: not in STATE.md's "Revisions used" line, and fab/REV/ is absent or not ordered.
A revision is used once it is ORDERED, not when it is released [reported: HV pulse board, 2026-12-10: several review passes
followed the first release; burning a letter per release would have skipped letters with no board built].
Until then, a new release of the same REV replaces fab/REV/ (git keeps the old one): fab/REV/README.md must still say
"Not ordered yet". Writing the order number into that README (and REV into "Revisions used") freezes it for good.
On success writes fab/REV/RELEASE.json (commit, hashes, checks) and reminds you what to record."""
import datetime, hashlib, json, os, re, shutil, subprocess, sys


def sh(*cmd):
    r = subprocess.run(cmd, capture_output=True, text=True)
    return r.returncode, r.stdout.strip()


def design_changes(since, audit=False):
    """Files other than notes changed between commit `since` and HEAD; None if `since` is unknown. Reviewers' audit
    folders and check output never count; with audit=True check scripts don't either (the checks gate covers them)."""
    rc, out = sh('git', 'diff', '--name-only', since, 'HEAD')
    if rc:
        return None
    def counts(f):
        dirs = f.split('/')[:-1]
        if f.endswith('.md') or f.endswith('checks/last_run.json') or 'audit' in dirs or 'fab' in dirs:   # fab/ is release output
            return False
        if 'checks' in dirs:                      # checks/out/ is check output; the scripts count unless audit=True
            return not audit and 'out' not in dirs
        return True
    return [f for f in out.splitlines() if f and counts(f)]


def latest_round(audit):
    """The section of AUDIT.md for the highest-numbered round; files list rounds newest first or last, so use the number."""
    parts = re.split(r'\n(?=### Round )', '\n' + audit)[1:]   # '\n' +: a round on the first line counts too
    num = lambda p: int(re.match(r'### Round (\d+)', p).group(1)) if re.match(r'### Round (\d+)', p) else -1
    return max(parts, key=num) if parts else None


def sha(p):
    try:
        return hashlib.sha256(open(p, 'rb').read()).hexdigest()[:12]
    except OSError:
        return 'missing'


def main(rev, files):
    why = []
    rc, head = sh('git', 'rev-parse', '--short', 'HEAD')
    if rc:
        return print('not a git repository: commit the project first') or 1
    rc, dirty = sh('git', 'status', '--porcelain', '--untracked-files=no')
    if dirty:
        why.append('working tree has uncommitted changes:\n    ' + dirty.replace('\n', '\n    '))
    if not files:
        why.append('no fab files given')
    output_names = {'RELEASE.json'}
    for f in files:
        name = os.path.basename(f)
        if name in output_names:
            why.append(f'{f}: duplicate or reserved output name {name}')
        output_names.add(name)
        if not os.path.isfile(f):
            why.append(f'{f}: not found')
    try:
        run = json.load(open('checks/last_run.json'))
        moved = design_changes(run.get('git_head', ''))
        if moved is None or moved:
            why.append(f"design files changed since checks ran at {run.get('git_head')}: run checks/run_all.py"
                       + (f" ({', '.join(moved[:5])})" if moved else ''))
        if not isinstance(run['results'], list) or not run['results']:
            why.append('no check results: configure and run checks/run_all.py')
        verified_files = {}
        for x in run['results']:
            if x['status'] == 'fail' and x.get('advisory'):
                print(f"note: advisory check failed (does not block): {x['name']}: {x['advisory']}")
            elif x['status'] != 'pass':
                why.append(f"check {x['status']}: {x['name']}: {x['summary']}")
            for f, h in x['files'].items():
                if h == 'missing' or sha(f) != h:
                    why.append(f"{f} is missing or changed after check '{x['name']}' ran")
                elif x['status'] == 'pass':
                    verified_files[os.path.abspath(f)] = h
        for f in files:
            if os.path.abspath(f) not in verified_files:
                why.append(f'{f}: no matching hash from a passing check')
    except (OSError, ValueError, KeyError, TypeError):
        why.append('no valid checks/last_run.json: run checks/run_all.py')
    if os.path.exists('checks/generated.json'):
        rc, out = sh(sys.executable, os.path.join(os.path.dirname(os.path.abspath(__file__)), 'drift.py'), 'check')
        if rc:
            why.append('hand edits not folded into the generator:\n    ' + out.replace('\n', '\n    '))
    try:
        audit = open('AUDIT.md').read()
        last = latest_round(audit)
        if last is None:
            why.append('AUDIT.md has no round')
        else:
            m = re.search(r'Commit:\s*`?([0-9a-f]{7,40})', last)
            moved = design_changes(m.group(1), audit=True) if m else None
            if moved is None or moved:
                why.append(f"design files changed since the audited commit ({m.group(1) if m else 'none named'}): audit again"
                           + (f" ({', '.join(moved[:5])})" if moved else ''))
            for row in re.findall(r'^\|(.+)\|\s*$', last, re.M):
                cells = [c.strip() for c in row.split('|')]
                if len(cells) >= 6 and re.match(r'(BLOCKER|BUG)\b', cells[1].upper()) and not cells[-1].lower().startswith(('fixed', 'accepted')):
                    why.append(f'open {cells[1]} {cells[0]}: status "{cells[-1]}"')  # "BUG (gate)" counts as BUG
    except OSError:
        why.append('no AUDIT.md')
    used = re.search(r'Revisions used[^:]*:(.*)', open('STATE.md').read()) if os.path.exists('STATE.md') else None
    dst = os.path.join('fab', rev)
    readme = os.path.join(dst, 'README.md')
    unordered = os.path.isfile(readme) and 'Not ordered yet' in open(readme).read()
    if (os.path.exists(dst) and not unordered) or (used and re.search(rf'(?<![\w.]){re.escape(rev)}(?![\w.])', used.group(1))):
        why.append(f'revision {rev} is already used (ordered); pick the next one')
    if why:
        print(f'REFUSED: revision {rev} is not ready to order')
        for w in why:
            print('  - ' + w)
        return 1
    if os.path.exists(dst):                       # an unordered earlier release of this REV: replace it, keep its README
        keep = open(readme).read()
        shutil.rmtree(dst)
        os.makedirs(dst)
        open(readme, 'w').write(keep)
        print(f'replacing the unordered release in {dst}/ (README kept: update its commit and check table)')
    else:
        os.makedirs(dst)
    for f in files:
        shutil.copy2(f, dst)
    if not os.path.exists(readme):                # first release: a README that keeps the revision re-releasable
        open(readme, 'w').write(f'# Fab files - revision {rev}\n\nReleased {datetime.date.today().isoformat()} at commit {head}. '
                                f'Not ordered yet: re-releasing {rev} replaces this folder.\nWhen ordered, replace that line '
                                f'with: Ordered <date> from <fab>, order number <number>. These are the exact uploaded files.\n')
    json.dump({'revision': rev, 'date': datetime.date.today().isoformat(), 'commit': head,
               'files': {os.path.basename(f): verified_files[os.path.abspath(f)] for f in files}, 'checks': run['results']},
              open(os.path.join(dst, 'RELEASE.json'), 'w'), indent=1)
    print(f'RELEASED {rev} at {head} to {dst}/')
    print(f'Now: update fab/{rev}/README.md (commit, checks) and commit. Not ordered yet: re-releasing {rev} replaces it. When ordered: order number in that README, {rev} in STATE.md "Revisions used", a row in ORDERS.md')
    return 0


if __name__ == '__main__':
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    sys.exit(main(sys.argv[1], sys.argv[2:]))
