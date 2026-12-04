import contextlib
import io
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import Mock, patch

import omarchyplus as app


def result(stdout='', code=0, stderr=''):
    return subprocess.CompletedProcess([], code, stdout, stderr)


class ConfigTests(unittest.TestCase):
    def test_bindings_preserve_custom_keys_and_are_idempotent(self):
        original = 'o.bind("SUPER + Z", "Custom", "custom")\n'
        updated = app.replace_block(original)
        self.assertIn(original, updated)
        self.assertEqual(app.replace_block(updated), updated)
        self.assertEqual(updated.count('SUPER + SHIFT + F'), 1)
        self.assertEqual(updated.count('SUPER + ALT + SHIFT + F'), 1)

    def test_malformed_block_is_not_overwritten(self):
        for original in (app.BEGIN, app.END, app.END + '\n' + app.BEGIN):
            with self.assertRaises(RuntimeError):
                app.replace_block(original)

    def test_portal_preserves_other_routes(self):
        text = '[preferred]\ndefault=hyprland;gtk\norg.freedesktop.impl.portal.Secret=gnome-keyring\norg.freedesktop.impl.portal.FileChooser=folio;gtk\n'
        updated = app.portal_config(text)
        self.assertIn('FileChooser=gtk', updated)
        self.assertIn('Secret=gnome-keyring', updated)
        self.assertIn('default=hyprland;gtk', updated)
        self.assertEqual(app.portal_config(updated), updated)

    def test_invalid_portal_fails(self):
        with self.assertRaises(Exception):
            app.portal_config('not an ini file')


class PreviewTests(unittest.TestCase):
    def test_setup_preview_has_no_commands_writes_or_launches(self):
        with patch.object(app, 'Run') as run, patch.object(app, 'query') as query, patch.object(app, 'open_document') as open_doc, patch.object(app, 'execute') as execute:
            with contextlib.redirect_stdout(io.StringIO()) as output:
                self.assertEqual(app.main(['setup', '--dry-run']), 0)
            self.assertIn('plugin-manager', output.getvalue())
            self.assertIn('bazaar', output.getvalue())
            for mocked in (run, query, open_doc, execute):
                mocked.assert_not_called()

    def test_cleanup_preview_does_not_apply(self):
        with patch.object(app, 'apply_selection') as apply, contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(app.main(['cleanup', '--packages', 'kdenlive']), 0)
            apply.assert_not_called()

    def test_essential_or_arbitrary_targets_are_rejected(self):
        for name in ('omarchy', 'dolphin', 'folio', 'linux', 'anything;touch /tmp/bad'):
            with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
                app.main(['cleanup', '--packages', name, '--apply'])

    def test_headless_apply_refuses_before_changes(self):
        with patch.object(app.sys.stdin, 'isatty', return_value=False), patch.object(app, 'Run') as run:
            with self.assertRaises(RuntimeError):
                app.apply_selection(['dolphin'], [])
            run.assert_not_called()


class RemovalTests(unittest.TestCase):
    def test_unexpected_dependency_in_preview_blocks_removal(self):
        run = Mock()
        with patch.object(app, 'query', return_value=result('kdenlive\ndolphin\n')):
            with self.assertRaises(RuntimeError):
                app.remove_packages(run, ['kdenlive'])
        run.command.assert_not_called()

    def test_failed_preview_blocks_removal(self):
        run = Mock()
        with patch.object(app, 'query', return_value=result(code=1, stderr='required by another app')):
            with self.assertRaises(RuntimeError):
                app.remove_packages(run, ['kdenlive'])
        run.command.assert_not_called()

    def test_removal_is_exact_nonrecursive_and_verified(self):
        run = Mock()
        with patch.object(app, 'query', return_value=result('kdenlive\n')), patch.object(app, 'installed', return_value=False):
            app.remove_packages(run, ['kdenlive'])
        run.command.assert_called_once_with('sudo', 'pacman', '-R', '--', 'kdenlive')

    def test_declined_removal_is_not_reported_as_success(self):
        with patch.object(app, 'query', return_value=result('kdenlive\n')), patch.object(app, 'installed', return_value=True):
            with self.assertRaises(RuntimeError):
                app.remove_packages(Mock(), ['kdenlive'])


class MigrationTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.home = Path(self.temp.name)
        (self.home / '.config/hypr').mkdir(parents=True)
        (self.home / '.config/hypr/hyprland.lua').write_text('-- test')
        self.env = patch.dict(os.environ, {'HOME': str(self.home), 'XDG_CONFIG_HOME': str(self.home / '.config'), 'XDG_DATA_HOME': str(self.home / '.local/share'), 'HYPRLAND_INSTANCE_SIGNATURE': 'test', 'XDG_CURRENT_DESKTOP': 'Hyprland'})
        self.env.start()
        self.addCleanup(self.env.stop)

    def test_failed_dolphin_install_keeps_folio(self):
        run = Mock()
        run.command.side_effect = subprocess.CalledProcessError(1, ['install'])
        with patch.object(app, 'dolphin_preflight'), patch.object(app, 'remove_packages') as remove:
            with self.assertRaises(subprocess.CalledProcessError):
                app.setup_dolphin(run)
            remove.assert_not_called()
            run.write.assert_not_called()

    def test_custom_launcher_is_preserved(self):
        path = self.home / '.local/bin/folio'
        path.parent.mkdir(parents=True)
        path.write_text('my own launcher')
        with patch.object(app, 'query', return_value=result()):
            with self.assertRaises(RuntimeError):
                app.dolphin_preflight()
        self.assertEqual(path.read_text(), 'my own launcher')

    def test_folio_removed_only_after_settings_and_reload(self):
        run = Mock()
        events = []
        run.command.side_effect = lambda *args: events.append(('command', args))
        run.write.side_effect = lambda *args, **kwargs: events.append(('write', str(args[0])))
        def query(*args):
            if args[0] == 'xdg-mime':
                return result('org.kde.dolphin.desktop\n')
            if args == ('hyprctl', '-j', 'binds'):
                return result(json.dumps([{'key': 'F', 'modmask': 65, 'arg': 'uwsm-app -- dolphin'}, {'key': 'F', 'modmask': 73, 'arg': 'omarchyplus-files-cwd'}]))
            return result()
        with patch.object(app, 'dolphin_preflight'), patch.object(app, 'installed', return_value=True), patch.object(app.Path, 'is_file', return_value=True), patch.object(app, 'query', side_effect=query), patch.object(app.shutil, 'which', return_value=str(self.home / '.local/bin/folio')), patch.object(app, 'remove_packages', side_effect=lambda *args: events.append(('remove', args[1]))):
            app.setup_dolphin(run)
        self.assertEqual(events[-1], ('remove', ['folio']))
        self.assertIn(('command', ('hyprctl', 'reload')), events)
        self.assertTrue(any('FileManager1.service' in str(e) for e in events))
        self.assertTrue(any('hyprland-portals.conf' in str(e) for e in events))

    def test_bad_folder_default_keeps_folio(self):
        run = Mock()
        with patch.object(app, 'dolphin_preflight'), patch.object(app, 'installed', return_value=True), patch.object(app.Path, 'is_file', return_value=True), patch.object(app, 'query', return_value=result('folio.desktop\n')), patch.object(app, 'remove_packages') as remove:
            with self.assertRaises(RuntimeError):
                app.setup_dolphin(run)
            remove.assert_not_called()

    def test_backups_preserve_first_version_and_absent_files(self):
        with patch.object(app, 'audit', return_value={'folder_default': 'folio.desktop', 'browser_default': 'chrome'}):
            run = app.Run()
            path = self.home / 'existing.conf'
            path.write_text('original')
            run.write(path, 'first change')
            run.write(path, 'second change')
            self.assertEqual(Path(run.backups[str(path)]).read_text(), 'original')
            new = self.home / 'new.conf'
            run.write(new, 'new')
            self.assertIsNone(run.backups[str(new)])
            run.event('test', 'failed', 'intentional')
            with contextlib.redirect_stdout(io.StringIO()):
                report = run.finish()
            self.assertIn('failed', report.read_text())
            self.assertTrue((run.directory / 'after.json').exists())

    def test_symlink_backup_refused(self):
        with patch.object(app, 'audit', return_value={}):
            run = app.Run()
            target = self.home / 'target'
            target.write_text('do not overwrite')
            link = self.home / 'link'
            link.symlink_to(target)
            with self.assertRaises(RuntimeError):
                run.write(link, 'bad')
            self.assertEqual(target.read_text(), 'do not overwrite')

    def test_existing_bazaar_is_not_duplicated(self):
        run = Mock()
        with patch.object(app, 'installed', return_value=True), patch.object(app, 'query', return_value=result()):
            app.setup_app(run, 'bazaar')
        run.command.assert_not_called()

    def test_wrong_flathub_remote_blocks_bazaar_install(self):
        run = Mock()
        def query(*args):
            if args[1] == 'info':
                return result(code=1)
            return result('flathub\thttps://example.invalid/repo\n')
        with patch.object(app, 'installed', return_value=True), patch.object(app, 'query', side_effect=query):
            with self.assertRaises(RuntimeError):
                app.setup_app(run, 'bazaar')
        self.assertFalse(any(call.args[:2] == ('flatpak', 'install') for call in run.command.call_args_list))

    def test_dependency_plugins_are_manual_for_new_and_existing_installs(self):
        for name, (plugin_id, url) in app.PLUGINS.items():
            for existing in (False, True):
                with self.subTest(name=name, existing=existing):
                    manifest = self.home / '.config/omarchy/plugins' / plugin_id / 'manifest.json'
                    if existing:
                        manifest.parent.mkdir(parents=True, exist_ok=True)
                        manifest.write_text('{"id": "unexpected-existing-plugin"}')
                    run = Mock()
                    with patch.object(app, 'query') as query, contextlib.redirect_stdout(io.StringIO()) as output:
                        app.setup_app(run, name)
                    run.command.assert_not_called()
                    query.assert_not_called()
                    run.event.assert_called_once()
                    self.assertEqual(run.event.call_args.args[:2], (name, 'manual-action-required'))
                    self.assertIn(url, output.getvalue())
                    if existing:
                        self.assertEqual(manifest.read_text(), '{"id": "unexpected-existing-plugin"}')

    def test_failure_returns_nonzero_and_generates_report(self):
        run = Mock()
        run.finish.return_value = self.home / 'report.md'
        with patch.object(app.sys.stdin, 'isatty', return_value=True), patch.object(app.os, 'geteuid', return_value=1000), patch.object(app.shutil, 'which', return_value='/usr/bin/tool'), patch.object(app, 'confirm', return_value=True), patch.object(app, 'Run', return_value=run), patch.object(app, 'setup_app', side_effect=RuntimeError('install failed')), patch.object(app, 'open_document'), contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(app.apply_selection(['brave', 'steam'], []), 1)
        run.finish.assert_called_once()
        run.event.assert_called_with('setup', 'failed', 'install failed')


if __name__ == '__main__':
    unittest.main()
