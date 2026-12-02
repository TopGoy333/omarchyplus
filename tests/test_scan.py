import contextlib
import io
import os
from pathlib import Path
import tempfile
import time
import unittest
from unittest.mock import Mock, patch

import bloat_scan as scan
import omarchyplus as app
from test_setup import result


class ScanTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)

    def file(self, name, contents):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(contents)
        return path

    def run_scan(self, **kwargs):
        return scan.scan_files([self.root], minimum=1, **kwargs)

    def test_content_duplicates_not_just_names_or_sizes(self):
        a = self.file('one/a', b'same')
        b = self.file('two/b', b'same')
        self.file('three/a', b'else')
        report = self.run_scan()
        self.assertEqual(len(report['duplicates']), 1)
        group = report['duplicates'][0]
        self.assertEqual({f['path'] for f in group['files']}, {str(a), str(b)})
        self.assertEqual(group['logical_redundant_bytes'], 4)
        self.assertEqual(a.read_bytes(), b'same')

    def test_hardlinks_are_not_duplicate_copies(self):
        a = self.file('a', b'same')
        os.link(a, self.root / 'b')
        report = self.run_scan()
        self.assertEqual(report['duplicates'], [])
        self.assertEqual(report['hardlink_aliases'], 1)

    def test_hidden_dependencies_and_symlinks_are_skipped(self):
        target = self.file('a', b'same')
        (self.root / 'link').symlink_to(target)
        self.file('.hidden/b', b'same')
        self.file('node_modules/c', b'same')
        report = self.run_scan()
        self.assertEqual(report['files_checked'], 1)
        self.assertEqual(report['duplicates'], [])

    def test_age_uses_modification_not_access_time(self):
        old = self.file('old', b'1234')
        recent = self.file('recent', b'1234')
        now = time.time()
        os.utime(old, (now, now - 100 * 86400))
        os.utime(recent, (now - 100 * 86400, now))
        report = self.run_scan(large=4)
        self.assertEqual([f['path'] for f in report['old_files']], [str(old)])
        self.assertEqual(len(report['large_files']), 2)

    def test_hash_budget_labels_partial_results(self):
        self.file('a', b'same')
        self.file('b', b'same')
        report = self.run_scan(max_hash_bytes=4)
        self.assertEqual(report['duplicates'], [])
        self.assertIn('hash byte budget', report['limits_reached'])
        self.assertLessEqual(report['bytes_hashed'], 4)

    def test_entry_budget_and_time_budget(self):
        self.file('a', b'same')
        self.file('b', b'same')
        report = self.run_scan(max_files=1)
        self.assertEqual(report['entries_checked'], 1)
        self.assertIn('entry budget', report['limits_reached'])
        report = self.run_scan(seconds=0)
        self.assertIn('time budget', report['limits_reached'])

    def test_overlapping_roots_do_not_duplicate_results(self):
        self.file('nested/a', b'same')
        report = scan.scan_files([self.root, self.root / 'nested'], minimum=1)
        self.assertEqual(report['files_checked'], 1)
        self.assertEqual(report['duplicates'], [])

    def test_symlink_root_is_not_followed(self):
        self.file('nested/a', b'same')
        link = self.root / 'link'
        link.symlink_to(self.root / 'nested')
        report = scan.scan_files([link], minimum=1)
        self.assertEqual(report['files_checked'], 0)
        self.assertTrue(report['errors'])

    def test_changed_files_are_not_reported_as_duplicates(self):
        a = self.file('a', b'same')
        b = self.file('b', b'same')
        real_hash = scan.hashlib.sha256
        class ChangingHash:
            def __init__(self):
                self.digest = real_hash()
            def update(self, block):
                self.digest.update(block)
                a.write_bytes(b'changed')
                b.write_bytes(b'changed')
            def hexdigest(self):
                return self.digest.hexdigest()
        with patch.object(scan.hashlib, 'sha256', ChangingHash):
            report = self.run_scan()
        self.assertEqual(report['duplicates'], [])
        self.assertTrue(report['errors'])

    def test_terminal_control_characters_are_escaped(self):
        self.file('bad\x1b[31m\nname', b'same')
        report = self.run_scan(large=1)
        output = scan.render({'files': report})
        self.assertNotIn('\x1b', output)
        self.assertIn('\\x1b', output)
        self.assertIn('No report was saved', output)

    def test_files_only_cli_has_no_system_queries_or_writes(self):
        self.file('a', b'same')
        before = sorted(self.root.iterdir())
        with patch.object(scan, 'system_review') as system, contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(app.main(['scan', '--paths', str(self.root), '--files-only']), 0)
        system.assert_not_called()
        self.assertEqual(sorted(self.root.iterdir()), before)


class OfficeTests(unittest.TestCase):
    def test_libreoffice_is_recommended_and_not_cleanup(self):
        self.assertIn('libreoffice', app.RECOMMENDED)
        self.assertNotIn('libreoffice-fresh', app.REMOVABLE)

    def test_native_office_kept(self):
        run = Mock()
        with patch.object(app, 'installed', return_value=True):
            app.setup_app(run, 'libreoffice')
        run.command.assert_not_called()

    def test_flatpak_office_kept(self):
        run = Mock()
        with patch.object(app, 'installed', return_value=False), patch.object(app, 'query', return_value=result()):
            app.setup_app(run, 'libreoffice')
        run.command.assert_not_called()

    def test_missing_office_installed_and_verified(self):
        run = Mock()
        with patch.object(app, 'installed', side_effect=[False, False, True]), patch.object(app, 'query', return_value=result(code=1)):
            app.setup_app(run, 'libreoffice')
        run.command.assert_called_once_with('omarchy', 'pkg', 'add', 'libreoffice-fresh')

    def test_failed_office_install_not_reported_as_verified(self):
        run = Mock()
        with patch.object(app, 'installed', return_value=False), patch.object(app, 'query', return_value=result(code=1)):
            with self.assertRaises(RuntimeError):
                app.setup_app(run, 'libreoffice')
        run.event.assert_not_called()


class ReadOnlyEntryTests(unittest.TestCase):
    def test_default_entry_stays_readonly_across_repeated_runs(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / 'example').write_text('keep this')
            with patch.object(scan, 'run_query', return_value={'returncode': 0, 'output': directory}), patch.object(scan, 'system_review', return_value=None), patch.object(app, 'apply_selection') as apply, patch.object(app, 'Run') as run, patch.object(app, 'open_document') as open_doc, contextlib.redirect_stdout(io.StringIO()) as output:
                for _ in range(2):
                    self.assertEqual(app.main([]), 0)
                for forbidden in (apply, run, open_doc):
                    forbidden.assert_not_called()
            self.assertEqual([p.name for p in root.iterdir()], ['example'])
            self.assertEqual((root / 'example').read_text(), 'keep this')
            self.assertIn('Suggestions for review:', output.getvalue())

    def test_omabloat_entry_rejects_mutating_options(self):
        import subprocess
        import sys
        entry = Path(app.ROOT) / 'bin/omabloat'
        for argument in ('setup', 'cleanup', '--apply'):
            result = subprocess.run([sys.executable, '-B', str(entry), argument], capture_output=True, text=True)
            self.assertEqual(result.returncode, 2)
            self.assertIn('unrecognized arguments', result.stderr)

    def test_omabloat_entry_scans_without_setup(self):
        import subprocess
        import sys
        with tempfile.TemporaryDirectory() as directory:
            result = subprocess.run([sys.executable, '-B', str(app.ROOT / 'bin/omabloat'), '--paths', directory, '--files-only'], capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn('Suggestions for review:', result.stdout)
            self.assertEqual(list(Path(directory).iterdir()), [])
