# Welcome to OmarchyPlus

OmarchyPlus helps you choose familiar apps and understand what changes on your PC.
Nothing changes just because you download the repository or open this guide.

For routine use, click **Check bloat** or run `./bin/omabloat`. Every run is
read-only and reports suggestions. There is no first-run auto-installer, scheduled
cleanup, or automatic switch into apply mode. Initial app setup is the separate
**Set up apps** action; you can skip it entirely. Running `./bin/omarchyplus`
without arguments also defaults to the read-only scan.

## Manual plugin setup

OmarchyPlus does not install, update, or enable Update Center or Plugin Manager,
including copies already installed. Selecting either in setup displays a link and
records **manual-action-required**, rather than reporting installation success.

- [Update Center](https://github.com/liambeck99/omarchy-update-center): update checks and reminders.
- [Plugin Manager (Omaplug)](https://github.com/fross100/omaplug): manage shell plugins.

If you want either plugin, review its source and installation instructions at the
links above, then install and enable it yourself. You can also skip them; the other
OmarchyPlus setup choices work independently.

Automatic installation is deferred because the supported installer downloads a
moving default branch without a commit-pinning option. OmarchyPlus cannot use it
to install a reviewed revision and verify the repository and commit before enabling.

## Your choices

- **Dolphin** replaces Files (the Folio package). KDE's file manager gives you a
  widely documented desktop workflow. The migration changes folder associations,
  both file-manager shortcuts, and the D-Bus service used for Show in folder.
  GTK handles file-selection dialogs after the switch. Folio is removed last.
- **Bazaar** is your graphical Flatpak app store. Use it to discover apps and inspect
  permissions. Flatpak apps and shared runtimes need additional disk space. Bazaar
  is not a replacement for pacman or Omarchy's system updates.
- **Brave** installs standard Brave, not Brave Origin, and becomes your default
  browser. Existing browsers, bookmarks, passwords, and profiles are kept. Import
  anything you need before considering another browser's removal.
- **LibreOffice** gives you documents, spreadsheets, and presentations. Setup keeps
  an existing native or Flatpak installation; otherwise it installs the native
  `libreoffice-fresh` package. It is not on the optional cleanup list.
- **Steam** uses Omarchy's installer so driver selection stays with Omarchy. Sign
  in afterward. Extra compatibility managers and emulator cores are not bundled.
- **Update Center** shows available updates and reminders. It performs background
  update checks according to its own settings. Review those settings after install.
- **Plugin Manager (Omaplug)** lets you manage installed shell plugins. Third-party
  plugins execute inside your desktop session; review their source and permissions.
- **Tailscale** is optional. Omarchy's installer enables the service, opens sign-in,
  accepts routes, permits your user to manage it, enables Taildrop into Downloads,
  and adds its bar integration. Choose it if you want to connect your own devices.

## What the Dolphin replacement changes

| Entry point | Result |
| --- | --- |
| Folder links / `inode/directory` | Dolphin |
| Super + Shift + F | Dolphin |
| Super + Alt + Shift + F | Dolphin in the active terminal's directory |
| Show in folder / FileManager1 | Dolphin after your next login |
| Application file picker | GTK portal after your next login |
| Omarchy helpers still calling `folio` | A small user-owned launcher forwards paths to Dolphin |
| Installed Folio application | Removed after replacement checks |

The compatibility launcher at `~/.local/bin/folio` is not the old application. It
keeps existing Omarchy launch helpers and Dropbox's folder action working. Its
support is for normal folder/path launches, not Folio-specific preview features.
No file under `/usr/share/omarchy` is edited. An Omarchy update can reintroduce a
package or reset settings; run the audit after major updates.

Existing bindings are preserved; an identifiable override block is appended.
The selected two keys will open Dolphin even if you previously assigned them to
another action. Backups are taken first. Log out and back in, then test both keys,
a folder link, a browser file upload, and Show in folder.

## What cleanup means

Open **Check bloat** from the OmarchyPlus bar panel for the original sectioned
Omabloat report: optional packages, web-app launchers, largest home folders,
orphan-package candidates, and review suggestions. Run `./bin/omarchyplus report`
for the same report from a terminal. It does not delete or save anything.

Use `./bin/omabloat` or `./bin/omarchyplus scan` for the detailed Downloads review:
duplicates, old/large files, and cache/Trash/journal totals. Choose other folders
with `scan --paths`.

“Not modified in 90 days” does not mean “not used in 90 days.” Access timestamps
are not reliable usage history, and scanning may update them. Duplicate files can
be intentional backups. Hard links and filesystem sharing mean logical duplicate
bytes are not necessarily reclaimable disk space. A partial scan states its limits.

You choose unused apps by name. Removing an unused video editor saves its package
space; removing a launcher does not necessarily improve memory use. Dependency
libraries are kept. OmarchyPlus never runs a blanket orphan removal, deletes your
documents, or clears browser profiles. It does not disable security services.

The setup report records actual outcomes, including a stopped or partially completed
setup. Treat **failed** as unfinished, even if earlier steps succeeded. Keep the
backup directory until you are satisfied with the setup.

## Learn your desktop

These commands show information or help:

```bash
omarchy commands
omarchy menu keybindings --print
omarchy install --help
omarchy plugin --help
```

Read what a command does before running its examples. Help pages should use
`--help`; a command without it may perform an action.

## Useful repositories to explore

Bookmark these first; downloading an entire list does not install the tools it lists.

- [Awesome Python](https://github.com/vinta/awesome-python): discover Python libraries
  when you have a particular project in mind.
- [tldr-pages](https://github.com/tldr-pages/tldr): concise command examples.
- [The Art of Command Line](https://github.com/jlevy/the-art-of-command-line): learn
  terminal concepts and everyday shell skills.
- [Omarchy](https://github.com/omacom/omarchy): the source of your desktop and its commands.
- [Omarchy plugin marketplace](https://plugins.omarchy.org/): explore optional plugins.

Official app sources: [Dolphin](https://apps.kde.org/dolphin/),
[Bazaar](https://flathub.org/apps/io.github.kolunmi.Bazaar),
[Update Center](https://github.com/liambeck99/omarchy-update-center), and
[Plugin Manager](https://github.com/fross100/omaplug).
