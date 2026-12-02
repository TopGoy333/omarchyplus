"""Bounded, on-demand storage review. No deletion, persistence, or usage claims."""
from collections import defaultdict
import datetime
import hashlib
import os
from pathlib import Path
import stat
import subprocess
import time

MIB = 1024 ** 2
SKIP_DIRS = {'node_modules', 'venv', '__pycache__', 'lost+found'}


def signature(info):
    return (info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns, info.st_ctime_ns)


def scan_files(roots, *, days=90, minimum=MIB, large=100 * MIB,
               max_files=20000, max_hash_bytes=4 * 1024 ** 3, seconds=20):
    start = time.monotonic()
    now = time.time()
    result = {'roots': [], 'files_checked': 0, 'entries_checked': 0, 'bytes_hashed': 0,
              'hardlink_aliases': 0, 'skipped': 0, 'limits_reached': [], 'errors': [],
              'duplicates': [], 'old_files': [], 'large_files': [],
              'policy': {'age_days': days, 'duplicate_min_bytes': minimum,
                         'large_min_bytes': large, 'max_entries': max_files,
                         'max_hash_bytes': max_hash_bytes, 'seconds': seconds}}
    files = []
    seen = set()
    directories = set()

    def limit(reason):
        if reason not in result['limits_reached']:
            result['limits_reached'].append(reason)

    def timed_out():
        if time.monotonic() - start >= seconds:
            limit('time budget')
            return True
        return False

    def error(path, exc):
        result['skipped'] += 1
        if len(result['errors']) < 20:
            result['errors'].append({'path': str(path), 'reason': str(exc)})

    for root in roots:
        root = Path(root).expanduser().absolute()
        result['roots'].append(str(root))
        try:
            if root.is_symlink() or not root.is_dir():
                raise ValueError('Not a regular directory, or directory is a symlink')
            device = root.stat().st_dev
        except (OSError, ValueError) as exc:
            error(root, exc)
            continue
        stack = [root]
        while stack:
            if timed_out() or result['entries_checked'] >= max_files:
                if result['entries_checked'] >= max_files:
                    limit('entry budget')
                break
            directory = stack.pop()
            try:
                info = directory.stat(follow_symlinks=False)
                if not stat.S_ISDIR(info.st_mode) or info.st_dev != device:
                    result['skipped'] += 1
                    continue
                identity = (info.st_dev, info.st_ino)
                if identity in directories:
                    continue
                directories.add(identity)
                with os.scandir(directory) as entries:
                    for entry in entries:
                        if timed_out() or result['entries_checked'] >= max_files:
                            if result['entries_checked'] >= max_files:
                                limit('entry budget')
                            break
                        result['entries_checked'] += 1
                        try:
                            if entry.is_symlink() or entry.name.startswith('.'):
                                result['skipped'] += 1
                                continue
                            info = entry.stat(follow_symlinks=False)
                            if info.st_dev != device:
                                result['skipped'] += 1
                            elif stat.S_ISDIR(info.st_mode):
                                if entry.name not in SKIP_DIRS:
                                    stack.append(Path(entry.path))
                                else:
                                    result['skipped'] += 1
                            elif stat.S_ISREG(info.st_mode):
                                identity = (info.st_dev, info.st_ino)
                                if identity in seen:
                                    result['hardlink_aliases'] += 1
                                    continue
                                seen.add(identity)
                                result['files_checked'] += 1
                                item = {'path': entry.path, 'bytes': info.st_size,
                                        'modified': datetime.datetime.fromtimestamp(info.st_mtime, datetime.timezone.utc).isoformat(),
                                        'age_days': max(0, int((now - info.st_mtime) / 86400))}
                                files.append((item, signature(info)))
                                if now - info.st_mtime >= days * 86400:
                                    result['old_files'].append(item)
                                if info.st_size >= large:
                                    result['large_files'].append(item)
                        except OSError as exc:
                            error(entry.path, exc)
            except OSError as exc:
                error(directory, exc)
    by_size = defaultdict(list)
    for item, original in files:
        if item['bytes'] >= minimum:
            by_size[item['bytes']].append((item, original))
    for size, candidates in sorted(by_size.items(), reverse=True):
        if len(candidates) < 2:
            continue
        hashes = defaultdict(list)
        for item, original in candidates:
            if timed_out():
                break
            if result['bytes_hashed'] + size > max_hash_bytes:
                limit('hash byte budget')
                continue
            try:
                # Never follow a file symlink swapped in after enumeration. Verify
                # inode, size, and timestamps before and after reading the content.
                flags = os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK
                with os.fdopen(os.open(item['path'], flags), 'rb') as stream:
                    info = os.fstat(stream.fileno())
                    if not stat.S_ISREG(info.st_mode) or signature(info) != original:
                        raise ValueError('File changed before hashing')
                    digest = hashlib.sha256()
                    remaining = size
                    while remaining:
                        if timed_out():
                            raise ValueError('Time budget reached during hashing')
                        block = stream.read(min(MIB, remaining))
                        if not block:
                            raise ValueError('File shortened during hashing')
                        digest.update(block)
                        remaining -= len(block)
                        result['bytes_hashed'] += len(block)
                    if signature(os.fstat(stream.fileno())) != original:
                        raise ValueError('File changed during hashing')
                if signature(os.stat(item['path'], follow_symlinks=False)) != original:
                    raise ValueError('File replaced after hashing')
                hashes[digest.hexdigest()].append((item, original))
            except (OSError, ValueError) as exc:
                error(item['path'], exc)
        for digest, matches in hashes.items():
            stable = []
            for item, original in matches:
                try:
                    if signature(os.stat(item['path'], follow_symlinks=False)) != original:
                        raise ValueError('File changed before report')
                    stable.append(item)
                except (OSError, ValueError) as exc:
                    error(item['path'], exc)
            if len(stable) > 1:
                result['duplicates'].append({'sha256': digest, 'files': stable,
                    'logical_redundant_bytes': size * (len(stable) - 1)})
        if timed_out():
            break
    result['old_files'].sort(key=lambda item: item['bytes'], reverse=True)
    result['large_files'].sort(key=lambda item: item['bytes'], reverse=True)
    result['elapsed_seconds'] = round(time.monotonic() - start, 2)
    return result


def run_query(*args):
    try:
        process = subprocess.run(args, capture_output=True, text=True, timeout=5, check=False)
        return {'returncode': process.returncode, 'output': process.stdout.strip(), 'error': process.stderr.strip()}
    except (OSError, subprocess.TimeoutExpired) as exc:
        return {'returncode': -1, 'output': '', 'error': str(exc)}


def system_review():
    orphans = run_query('pacman', '-Qdtq')
    # pacman uses 1 for an empty query; don't hide database errors on stderr.
    if orphans['returncode'] == 1 and not orphans['error'] and not orphans['output']:
        orphans['returncode'] = 0
    sizes = {}
    for name, path in (('package_cache', Path('/var/cache/pacman/pkg')),
                       ('trash', Path(os.environ.get('XDG_DATA_HOME', str(Path.home() / '.local/share'))) / 'Trash')):
        sizes[name] = run_query('du', '-sx', '--block-size=1', '--', str(path))
    return {'orphan_packages': orphans, 'storage': sizes,
            'journal': run_query('journalctl', '--disk-usage')}


def human_bytes(value):
    for unit in ('B', 'KiB', 'MiB', 'GiB', 'TiB'):
        if value < 1024 or unit == 'TiB':
            return f'{value:.1f} {unit}'
        value /= 1024


def printable(value):
    # Names may contain terminal escapes/newlines. Repr escapes control characters.
    return ascii(str(value))


def render(report):
    scan = report['files']
    lines = ['Omabloat — read-only storage review', '',
             'Old or large does not mean unused. Review before deleting.',
             'Age is last modification, not last use/access. Reading may update access times.',
             'Duplicate groups match size and full SHA-256; no keeper is chosen.',
             'Logical duplicate sizes are not guaranteed recoverable space (hard links, reflinks, compression).', '',
             'Folders: ' + ', '.join(printable(root) for root in scan['roots']),
             f"Checked {scan['files_checked']} files; hashed {human_bytes(scan['bytes_hashed'])}.",
             f"Skipped {scan['skipped']} entries; ignored {scan['hardlink_aliases']} repeated inode aliases."]
    if scan['limits_reached']:
        lines += ['PARTIAL SCAN: ' + ', '.join(scan['limits_reached'])]
    if scan['errors']:
        lines += ['INCOMPLETE COVERAGE: some paths were unavailable or changed while being scanned.']
    lines += ['', f"Duplicate-content groups: {len(scan['duplicates'])}"]
    for group in scan['duplicates'][:20]:
        lines += [f"  {human_bytes(group['logical_redundant_bytes'])} logically redundant:"]
        lines += [f"    {printable(item['path'])}" for item in group['files'][:20]]
        if len(group['files']) > 20:
            lines += [f"    ... {len(group['files']) - 20} more; use --json for all paths"]
    if len(scan['duplicates']) > 20:
        lines += ['  Showing first 20 groups; use --json for all results.']
    for title, key in ((f"Files not modified for at least {scan['policy']['age_days']} days", 'old_files'), ('Large files', 'large_files')):
        lines += ['', f'{title}: {len(scan[key])} (largest 20 shown)']
        for item in scan[key][:20]:
            lines += [f"  {human_bytes(item['bytes'])} | modified {item['modified']} | {printable(item['path'])}"]
    if scan['errors']:
        lines += ['', 'Unavailable/changed files (first 20):']
        lines += [f"  {printable(item['path'])}: {printable(item['reason'])}" for item in scan['errors']]
    system = report.get('system')
    if system:
        lines += ['', 'Orphan-package candidates (not automatically safe to remove):']
        query = system['orphan_packages']
        lines += [printable(query['output']) if query['returncode'] == 0 and query['output'] else ('  None found.' if query['returncode'] == 0 else '  Unavailable: ' + printable(query['error']))]
        lines += ['', 'Storage totals — not estimates of disposable data:']
        for name, query in {**system['storage'], 'journal': system['journal']}.items():
            lines += [f"  {name}: " + (printable(query['output']) if query['returncode'] == 0 else 'unavailable: ' + printable(query['error']))]
        lines += ['Package caches support downgrades; journals support troubleshooting; Trash may contain files you want back.']
    lines += ['', 'Suggestions for review:']
    if scan['duplicates']:
        lines += ['- Compare duplicate locations and keep any intentional backups. Decide which copy you need before moving anything to Trash.']
    if scan['old_files']:
        lines += ['- Review old downloads for installers or archives you no longer need. Keep documents and backups you still use.']
    if scan['large_files']:
        lines += ['- Start with the largest files: decide whether to keep them locally, archive them elsewhere, or move unwanted copies to Trash.']
    if system:
        lines += ['- Review why orphan-package candidates were installed; they can still be useful tools.',
                  '- Review Trash contents before emptying it. Retain package versions and logs needed for recovery.']
    if scan['limits_reached'] or scan['errors']:
        lines += ['- Scan smaller folders or increase --seconds for incomplete coverage. Files over the hashing budget need a separate comparison.']
    if not scan['duplicates'] and not scan['old_files'] and not scan['large_files']:
        lines += ['- No file candidates found within this scan scope and its thresholds. This is not a whole-PC clean bill of health.']
    lines += ['', 'This report never starts setup, installs apps, or removes anything—even on its first run.',
              'No files, packages, or caches were deleted. No report was saved.']
    return '\n'.join(lines)
