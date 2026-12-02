# Release checks

The current source is a development preview. Do not advertise stable compatibility
until the desktop integration matrix below has been exercised in disposable VMs.

Local checks completed on December 2, 2026: 38 Python tests, manifest validation,
QML lint, and a rendered bar-widget preview without QML errors. The read-only audit
was checked on Omarchy `4.0.0.r8690.gc976422-1`. This does not establish compatibility
with every marketplace runtime. Package installation/removal was not run on the
developer's desktop. The captured widget is in `preview.png`.
The expanded popup compiles and its open state reports no QML errors in the
preview harness; that harness captures only the bar strip, so full popup layout
and button interaction still need a live desktop check.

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
