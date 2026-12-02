"""Regression checks for the bar's original read-only report."""
import contextlib
import io
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

import omarchyplus as app


class ReportTests(unittest.TestCase):
    def test_report_dispatches_bundled_script_and_propagates_failure(self):
        with patch.object(app.subprocess, 'run', return_value=subprocess.CompletedProcess([], 7)) as run:
            self.assertEqual(app.main(['report']), 7)
        run.assert_called_once_with(['bash', str(app.ROOT / 'find-omarchy-bloat.sh')], check=False)

    def test_report_rejects_apply_before_launch(self):
        with patch.object(app.subprocess, 'run') as run, contextlib.redirect_stderr(io.StringIO()):
            with self.assertRaises(SystemExit) as error:
                app.main(['report', '--apply'])
        self.assertEqual(error.exception.code, 2)
        run.assert_not_called()

    def test_sectioned_report_handles_unreadable_folders_without_error_wall(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            fake_bin = root / 'bin'
            fake_bin.mkdir()
            home = root / 'home'
            home.mkdir()
            keep = home / 'keep.txt'
            keep.write_text('keep me')
            # Whitelist read-only package queries; fail any other invocation.
            fixtures = {
                'pacman': '''case "$1" in
-Q) [ "$2" = kdenlive ] ;;
-Qdtq) echo example-orphan ;;
*) echo 'UNEXPECTED COMMAND' >&2; exit 99 ;;
esac
''',
                'du': "echo '13G  /example/Downloads'\necho 'Permission denied' >&2\nexit 1\n",
            }
            for name, body in fixtures.items():
                target = fake_bin / name
                target.write_text('#!/bin/sh\n' + body)
                target.chmod(0o755)
            before = keep.stat()
            env = {**os.environ, 'HOME': str(home), 'PATH': str(fake_bin) + os.pathsep + os.environ['PATH']}
            for _ in range(2):
                result = subprocess.run(['bash', str(app.ROOT / 'find-omarchy-bloat.sh')], env=env,
                                        capture_output=True, text=True, timeout=10)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(result.stderr, '')
                for text in ('╔', '[FOUND] kdenlive', '[ORPHAN] example-orphan',
                             '13G', 'Partial home scan', 'Recommendations:', 'No report was saved.'):
                    self.assertIn(text, result.stdout)
                self.assertNotIn('Permission denied', result.stdout)
                self.assertNotIn('\x1b', result.stdout)
                self.assertNotIn('pacman -R', result.stdout)
            self.assertEqual(list(home.iterdir()), [keep])
            self.assertEqual(keep.read_text(), 'keep me')
            self.assertEqual(keep.stat().st_mtime_ns, before.st_mtime_ns)
