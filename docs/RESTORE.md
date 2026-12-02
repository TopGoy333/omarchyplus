# Recovery and removal

Setup stops at the first failed item and returns a nonzero exit code. Earlier
successful steps remain applied. This is not a full transactional OS rollback.

## Find your report

Each run has a private directory under `$XDG_DATA_HOME/omarchyplus/runs/`, normally
`~/.local/share/omarchyplus/runs/`. Read `YOUR-SETUP.md` and `state.json`. The latter
maps original file paths to their exact backups; a null value means the file did
not exist before that run. `after.json` contains the final observed state.

Restore only files changed by the run you want to undo. Compare them first if you
have made other changes since setup. Restore runs in reverse chronological order.
Backups cover OmarchyPlus's direct configuration edits. Omarchy's own app installers
may change additional policies, flags, services, or extensions; those are not a
complete system snapshot. Use an OS snapshot for whole-system rollback.

## Restore Files/Folio

1. Reinstall it: `omarchy pkg add folio`.
2. Restore `hypr/bindings.lua` and both `xdg-desktop-portal` preference files from
   their listed backups. Remove a new file only when its backup mapping is null
   and you have confirmed it still contains only OmarchyPlus changes.
3. Restore the saved user `org.freedesktop.FileManager1.service`, or remove the
   OmarchyPlus copy when no previous file existed.
4. Restore the saved MIME configuration, or set the previous folder handler from
   the report using `xdg-mime default folio.desktop inode/directory` for Folio.
5. Restore/remove the two managed launchers `~/.local/bin/folio` and
   `~/.local/bin/omarchyplus-files-cwd` using the same backup mapping.
6. Run `hyprctl reload` and `hyprctl configerrors`. Log out and back in.

Keep Dolphin installed until the restored file manager and pickers work. Neither
removing Folio nor restoring it deletes your documents or its personal settings.

## Other choices

- Change your browser back with `omarchy default browser <previous-choice>` using
  the previous choice in your report.
- Remove an optional native app through Omarchy's package menu after reviewing its
  dependencies. Installing a replacement does not import or delete personal data.
- Remove the user Bazaar install with `flatpak uninstall --user io.github.kolunmi.Bazaar`.
  Do not use that command for an installation that already existed system-wide.
  Other Flatpaks and the Flathub remote remain.
- Remove Update Center with `omarchy plugin remove liambeck99.update-center`.
- Remove Plugin Manager with `omarchy plugin remove omaplug`.
- For Tailscale, use its sign-out/disconnect controls and Omarchy's supported
  removal flow. Package removal alone is not a reversal of all network/service setup.
- Remove OmarchyPlus's bar entry with `omarchy plugin remove topgoy333.omarchyplus`.
  Your apps, desktop settings, compatibility launchers, and reports remain.

Keep the reports outside the plugin checkout so a plugin update/removal cannot
wipe your recovery information.
