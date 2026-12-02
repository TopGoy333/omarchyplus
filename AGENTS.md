# OmarchyPlus

Beginner setup and optional Omabloat cleanup for Omarchy. The Python CLI is the
source of truth; the QML plugin opens it in a terminal.

- Audit and preview modes must be read-only, including no log/cache writes.
- Never edit `/usr/share/omarchy` or execute downloaded shell scripts.
- Use subprocess argument arrays, never shell interpolation.
- Install and verify replacements before removing an old application.
- Only remove explicitly selected allowlisted packages with `pacman -R`.
  Never recursively remove dependencies, bypass dependency checks, or auto-remove orphans.
- Back up user configuration and record partial failures honestly.
- Do not claim speed or memory gains without measurements.
- Run `python3 -B -m unittest discover -s tests -v` after backend changes.
- Validate QML with the installed Omarchy plugin tools.
- Test destructive integration in a disposable Omarchy VM, not the developer's desktop.
- Brief cache persistence remains a separate integration. Do not ship the old
  cache-only wrapper as a working solution.
