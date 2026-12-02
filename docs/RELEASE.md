# Release checks

## 1.0.0 — December 2, 2026

- Fixed **Check bloat** to invoke `omarchyplus report`, which runs the bundled
  `find-omarchy-bloat.sh` instead of the detailed Downloads scanner.
- Restored the original Omabloat layout: boxed title, colored section headings,
  optional packages, web-app launchers, largest home folders, and orphan candidates.
- Kept the plain **+** bar icon and read-only behavior: no setup, sudo, deletion,
  or report persistence. Detailed file scanning remains available via the CLI.
- Jimmy confirmed the installed button works locally and approved the report.

Validation: 44 Python tests, Bash syntax check, manifest validation, QML lint,
and a rendered bar-widget preview passed. The report also completed against the
local home directory. These checks do not establish compatibility with every
marketplace runtime. Package installation/removal and recovery still require the
disposable-VM matrix below; they were not exercised on the developer's desktop.

## Automated checks

- Python tests pass without invoking package managers or changing the desktop.
- `audit`, `setup --dry-run`, and cleanup preview write no files.
- `omarchy plugin validate .` accepts the manifest.
- QML lint and `omarchy agent look plugin .` have no plugin-owned errors.
- Confirm the bar entry works on horizontal, vertical, and transparent bars.

## Desktop integration matrix

On a fresh supported Omarchy installation and an already-customized one:

1. Record the exact Omarchy, Hyprland, and Python versions.
2. Apply Dolphin alone. Verify MIME defaults, both hotkeys, Show in folder,
   browser upload/download pickers, Omarchy file launch helpers, and Dropbox's
   folder action if installed. Repeat after logout/login.
3. Confirm `pacman -Q folio` fails and `command -v folio` resolves to the documented
   compatibility launcher. Confirm the desktop session PATH resolves it too.
4. Repeat setup: no duplicate binding block, no lost custom settings.
5. Test failed install, declined package removal, incompatible config, offline
   downloads, and existing custom launchers. Folio must remain if prerequisites fail.
6. Restore the run's backups and reinstall Folio; verify all entry points again.
7. Install Bazaar with and without existing user/system installations. Launch it
   and install/uninstall a small Flatpak.
8. Check Brave defaults, Steam startup, Tailscale authentication, Update Center,
   and Plugin Manager. Check plugin enabled state and bar placement.
9. Remove selected optional apps, confirm exact transaction targets and report.
10. Run an Omarchy update and check defaults, bindings, compatibility launchers,
    portals, and whether upstream reintroduced Folio.
11. Open **Check bloat** from the popup and verify the boxed title, colored sections,
    package/web-app lists, and home-folder sizes. Confirm no sudo or cleanup runs.
    Run `bin/omarchyplus scan` separately to check duplicate
    content, old/large files, skipped paths, and partial-scan notices. Confirm that
    file contents and modification times remain unchanged. Access times may change.
12. Test LibreOffice with existing native, user Flatpak, and system Flatpak copies;
    confirm no additional copy is installed. Test a new native installation too.

## Brief integration remains

The local prototype writes into Brief's disposable `tldr-data` cache. A proper
integration must store custom pages outside that cache and merge/reindex them on
in-app refresh. Test a successful refresh, failed/offline refresh, restart, changed
Omarchy commands, and removal of obsolete generated entries. Label executable
examples accurately and use `--help` for showing usage. Do not patch installed
Flatpak files or ship a polling race as a durable fix.

## Publishing

Use one public repo with root `manifest.json`, `README.md`, and `LICENSE`, with no
symlinks. Publish the reviewed source and a real preview image. Follow the
[marketplace submission guide](https://plugins.omarchy.org/publish.html). Submission
and approval are separate from local validation; don't claim marketplace verification.

The previous Omabloat checkout stays intact as history. Once migration is released,
point its README at OmarchyPlus and archive it rather than maintaining two installers.
