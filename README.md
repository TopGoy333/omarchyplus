# OmarchyPlus 1.0.0

A guided beginner setup for Omarchy: familiar apps, a graphical app store, plugin
management, and optional cleanup with explanations and backups.

**Version 1.0.0** fixes **Check bloat** to open the original-style, read-only
Omabloat report, with a boxed title and readable colored sections. The bar icon
remains a plain **+**. The button has been confirmed working locally.

App installation and recovery still need the complete disposable-VM integration
checks described in [release checks](docs/RELEASE.md).

![OmarchyPlus bloat report](docs/omarchyplus-bloat-report.png)

The **Check bloat** report is read-only and interactive — it lists what's taking space (optional preinstalled packages, web-app launchers, top disk consumers, orphaned candidates, installed graphical utilities) and then asks *you* individually what to act on. It never removes anything by itself; removal only happens later through Omarchy menu → Remove → Package after you choose. This screenshot is from one user's machine and shows real folder sizes — treat it as an example of the layout, not a recommendation for your system.

## What you get

| Choice | Purpose |
| --- | --- |
| Dolphin | Replace Files/Folio, including folder links, both shortcuts, file-picker routing, and Show in folder |
| Bazaar | Browse and install Flatpak apps through Flathub |
| LibreOffice | Documents, spreadsheets, and presentations; reuse existing native/Flatpak installations |
| Brave | Standard Brave browser, configured as your default |
| Steam | Omarchy's Steam installer with hardware-specific driver setup |
| Update Center (manual setup) | Guide links to `liambeck99/omarchy-update-center`; no automatic installation or enablement |
| Plugin Manager (manual setup) | Guide links to `fross100/omaplug`; no automatic installation or enablement |
| Tailscale (optional) | Connect your devices; requires sign-in and changes networking/service settings |

Omabloat is now the **read-only storage review inside OmarchyPlus**. It reports
findings and suggestions on every run, including the first. App setup and optional
package removal are separate, explicitly requested actions. It does not label essential fonts, file pickers, calculators,
or every graphical utility as bloat. Replacing an app can improve familiarity and
support options; it does not automatically make the computer faster. Dolphin and
Flatpak runtimes can increase disk usage.

## Start

Requirements: Omarchy with its current Lua Hyprland configuration for the Dolphin
migration, Python 3.10+, pacman, and internet access when installing. Audit, bloat,
and scan stay read-only; only optional cleanup uses `sudo`, asked for explicitly after
dependency checks. Omarchy's installers supply app dependencies. The Dolphin
migration requires `~/.local/bin` first in the desktop PATH and a working Hyprland
session. Legacy `.conf` Hyprland setups are refused before that migration.

```bash
git clone https://github.com/TopGoy333/omarchyplus.git
cd omarchyplus
./bin/omarchyplus audit
./bin/omabloat
```

Omarchy installs plugins from git directly (`omarchy plugin add`); cloning then running
the CLI is also supported. Either way it stays read-only until you choose setup or cleanup.

**Only want the bloat report? Stop here.** `bin/omabloat`, `bin/omarchyplus`
without arguments, and the panel's **Check bloat** button always scans read-only.
They never run setup, request sudo, or apply cleanup, regardless of previous runs.
`bin/omabloat` does not accept setup, cleanup, or `--apply` options.

### Optional first-time setup

Choose this separately if you want app replacements and installations:

```bash
./bin/omarchyplus setup --dry-run
./bin/omarchyplus setup
```

Setup opens [START-HERE.md](docs/START-HERE.md), lets you choose each item, previews
your choices, and asks before applying. Package managers retain their own prompts.
A download or clone alone cannot open a guide; the setup command does that.

Update Center and Plugin Manager selections only display manual setup links and
record `manual-action-required` in the report. OmarchyPlus leaves both new and
existing installations untouched. See [manual plugin setup](docs/START-HERE.md#manual-plugin-setup).

Run only the choices you want:

```bash
./bin/omarchyplus setup --apps dolphin bazaar update-center plugin-manager
```

After execution, a personalized `YOUR-SETUP.md` opens with successes, failures,
previous defaults, and backup locations. Reports live in
`~/.local/share/omarchyplus/runs/` (or `$XDG_DATA_HOME/omarchyplus/runs/`).
Log out and back in after replacing Folio to release old D-Bus/file-picker processes.

## Optional cleanup

### Check bloat

Click the bar's **+** button, then **Check bloat** for an on-demand report styled like
the [original Omabloat preview](https://github.com/TopGoy333/omabloat#see-it-working):
a boxed title, colored section headings, package and web-app lists, largest home
folders, orphan-package candidates, and review suggestions. It runs the bundled
`find-omarchy-bloat.sh` through `./bin/omarchyplus report`, is always read-only, never
requests sudo or installs apps, removes nothing, and saves no report. Color follows your terminal
palette and is disabled when redirected or when `NO_COLOR` is set.

The detailed file scanner remains available from the CLI and checks Downloads by default:

```bash
./bin/omarchyplus scan
./bin/omabloat --paths ~/Downloads --files-only
./bin/omarchyplus scan --paths ~/Downloads ~/Documents --days 180
./bin/omarchyplus scan --paths ~/Downloads --json --files-only
```

- Duplicate content: same size and full SHA-256, counting hard-linked aliases once.
- Files not modified in 90 days, with timestamps. Age does not prove disuse.
- Large files (100 MiB or more).
- Orphan-package candidates, package-cache and Trash totals, and journal usage.

The scanner never deletes anything or chooses which duplicate to keep. Cache and
journal totals are not guaranteed reclaimable space. Hidden entries, symlinks,
nested mounts, and common dependency directories are skipped. Duplicate hashing
starts at 1 MiB. Each scan has a 20-second, 20,000-entry, and 4 GiB hashing budget;
partial scans are labeled. System queries have separate five-second timeouts.
Use `--seconds 60` for a longer file scan. Results are printed, not saved. Reading
files can update filesystem access times; **last modified** is used for age.

### Remove selected apps

```bash
./bin/omarchyplus cleanup --packages kdenlive moonlight-qt
./bin/omarchyplus cleanup --packages kdenlive moonlight-qt --apply
```

The first command only previews. Only named, allowlisted packages are removed.
Pacman checks dependencies and prompts. Personal files, browser profiles, caches,
journals, and orphan packages are not automatically deleted. Folio removal belongs
to the Dolphin migration so it cannot bypass replacement checks.

## Bar plugin

The root contains a plugin manifest and a small bar panel. Install it with:

```bash
omarchy plugin add https://github.com/TopGoy333/omarchyplus --enable
```

Left-click **+** for **Check bloat**, **Set up apps**, and **Beginner guide**.
Right-click opens the guide directly.
The widget performs no background scans or installs. Installing the widget does
not automatically install apps. The CLI remains usable without the widget.

Remove the widget with:

```bash
omarchy plugin remove topgoy333.omarchyplus
```

Removing it does **not** uninstall your chosen apps or restore desktop settings.
See [recovery and removal](docs/RESTORE.md).

## Development

No Python dependencies or build step are needed.

```bash
python3 -B -m unittest discover -s tests -v
omarchy plugin validate .
qmllint -I /usr/share/omarchy/shell BarWidget.qml
```

See the [release checks](docs/RELEASE.md) before publishing. The old Omabloat repo
is the MIT-licensed source of the bundled read-only `find-omarchy-bloat.sh`.
The report keeps its sectioned layout with terminal colors and individual-review
suggestions; its installers and cleanup scripts are not bundled.

Brief's Omarchy command integration is not included yet. Its custom pages need
persistent storage and correct handling of in-app cache updates before release.

License: MIT. Independent community project; not an official Omarchy distribution.
