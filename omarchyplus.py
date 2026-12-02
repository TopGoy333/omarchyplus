"""Guided Omarchy setup. Reading and planning never mutate the desktop."""
import argparse
import configparser
import datetime
import fcntl
import io
import json
import os
from pathlib import Path
import shlex
import shutil
import subprocess
import sys

# Direct `python omarchyplus.py scan` must be read-only too, not just bin/omarchyplus.
sys.dont_write_bytecode = True

ROOT = Path(__file__).resolve().parent
BAZAAR = "io.github.kolunmi.Bazaar"
PLUGINS = {
    "update-center": ("liambeck99.update-center", "https://github.com/liambeck99/omarchy-update-center.git"),
    "plugin-manager": ("omaplug", "https://github.com/fross100/omaplug"),
}
APPS = {
    "dolphin": "Replace Files/Folio: Dolphin, folder defaults, both shortcuts, GTK file picker, compatibility launcher; remove Folio last.",
    "bazaar": "Install the Bazaar Flatpak store from Flathub (per-user).",
    "libreoffice": "Install LibreOffice for documents, spreadsheets, and presentations; keep an existing native or Flatpak copy.",
    "brave": "Install standard Brave and make it the default browser. Keep existing browser data.",
    "steam": "Install Steam through Omarchy's graphics-driver-aware installer; Steam may open.",
    "tailscale": "Enable Tailscale, sign in, accept routes, enable Taildrop, and add its bar integration.",
    "update-center": "Install/enable Update Center. It checks available updates and provides reminders.",
    "plugin-manager": "Install/enable Omaplug to manage your shell plugins.",
}
RECOMMENDED = ["dolphin", "bazaar", "libreoffice", "brave", "steam", "update-center", "plugin-manager"]
REMOVABLE = {
    "kdenlive": "Video editor: remove only if you do not edit videos.",
    "obs-studio": "Recording/streaming studio: remove only if you do not use it.",
    "xournalpp": "Handwritten notes/PDF annotation: remove only if unused.",
    "pinta": "Image editor: remove only if unused.",
    "moonlight-qt": "Game-streaming client: remove if you do not stream from another PC.",
    "nautilus": "GNOME Files: remove only after Dolphin is the folder default.",
}
BEGIN = "-- BEGIN OMARCHYPLUS FILE MANAGER"
END = "-- END OMARCHYPLUS FILE MANAGER"
BINDINGS = '''o.rebind("SUPER + SHIFT + F", "File manager", { launch = "dolphin" })
o.rebind("SUPER + ALT + SHIFT + F", "File manager (cwd)", "omarchyplus-files-cwd")'''


def query(*args):
    try:
        return subprocess.run(args, text=True, capture_output=True, check=False)
    except FileNotFoundError:
        return subprocess.CompletedProcess(args, 127, "", f"Missing command: {args[0]}")


def installed(package):
    return query("pacman", "-Q", package).returncode == 0


def execute(*args):
    print("  $", shlex.join(args), flush=True)
    subprocess.run(args, check=True)


def config_home():
    return Path(os.environ.get("XDG_CONFIG_HOME", str(Path.home() / ".config")))


def data_home():
    return Path(os.environ.get("XDG_DATA_HOME", str(Path.home() / ".local/share")))


def replace_block(text):
    if text.count(BEGIN) != text.count(END) or text.count(BEGIN) > 1:
        raise RuntimeError("Malformed OmarchyPlus binding block; repair it first.")
    block = BEGIN + "\n" + BINDINGS + "\n" + END
    if BEGIN in text:
        start, stop = text.index(BEGIN), text.index(END) + len(END)
        if stop < start:
            raise RuntimeError("Malformed OmarchyPlus binding block.")
        return text[:start] + block + text[stop:]
    return text.rstrip() + "\n\n" + block + "\n"


def portal_config(text):
    parser = configparser.ConfigParser(interpolation=None, strict=True)
    parser.optionxform = str
    parser.read_string(text or "[preferred]\ndefault=hyprland;gtk\n")
    if not parser.has_section("preferred"):
        parser.add_section("preferred")
    parser.set("preferred", "org.freedesktop.impl.portal.FileChooser", "gtk")
    stream = io.StringIO()
    parser.write(stream, space_around_delimiters=False)
    return stream.getvalue()


def audit():
    packages = query("pacman", "-Qq")
    if packages.returncode:
        raise RuntimeError("Cannot read the package database. Omarchy/Arch is required.")
    present = set(packages.stdout.splitlines())
    return {
        "omarchy": query("omarchy", "version").stdout.strip(),
        "folder_default": query("xdg-mime", "query", "default", "inode/directory").stdout.strip(),
        "browser_default": query("omarchy", "default", "browser").stdout.strip(),
        "apps": {name: name in present for name in ("dolphin", "folio", "nautilus", "steam", "tailscale", "brave-bin", "libreoffice-fresh", "libreoffice-still")},
        "bazaar": any(query("flatpak", "info", scope, BAZAAR).returncode == 0 for scope in ("--user", "--system")),
        "plugins": {name: (config_home() / "omarchy/plugins" / value[0] / "manifest.json").is_file()
                    for name, value in PLUGINS.items()},
        "optional_cleanup": {name: reason for name, reason in REMOVABLE.items() if name in present},
        "home_free_bytes": shutil.disk_usage(Path.home()).free,
        "system_free_bytes": shutil.disk_usage("/").free,
        "note": "Installed does not mean unused. Replacing an app does not prove a performance gain.",
    }


class Run:
    """Durable per-run evidence, including backups and failures."""
    def __init__(self):
        self.before = audit()
        stamp = datetime.datetime.now(datetime.timezone.utc).strftime("%Y%m%dT%H%M%S.%fZ")
        self.directory = data_home() / "omarchyplus/runs" / stamp
        self.directory.mkdir(parents=True, mode=0o700)
        self.events = []
        self.backups = {}
        self.save()

    def save(self):
        state = {"before": self.before, "events": self.events, "backups": self.backups}
        target = self.directory / "state.json"
        temp = target.with_suffix(".tmp")
        temp.write_text(json.dumps(state, indent=2) + "\n")
        temp.replace(target)

    def event(self, action, status, detail):
        self.events.append({"action": action, "status": status, "detail": detail})
        self.save()

    def backup(self, path):
        path = Path(path)
        key = str(path)
        if key in self.backups:
            return
        if path.is_symlink():
            raise RuntimeError(f"Refusing to replace symlinked config: {path}")
        saved = None
        if path.exists():
            saved = str(self.directory / f"backup-{len(self.backups)}")
            shutil.copy2(path, saved)
        self.backups[key] = saved
        self.save()

    def write(self, path, contents, executable=False):
        path = Path(path)
        self.backup(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        temp = path.with_name(path.name + ".omarchyplus-tmp")
        with temp.open("x") as stream:
            stream.write(contents)
        temp.chmod(0o755 if executable else (path.stat().st_mode & 0o777 if path.exists() else 0o644))
        temp.replace(path)
        self.event(str(path), "changed", "Previous contents saved in state.json backups.")

    def command(self, *args):
        command = shlex.join(args)
        self.event(command, "started", "See terminal for package-manager output.")
        try:
            execute(*args)
        except (OSError, subprocess.CalledProcessError):
            self.event(command, "failed", "Command failed; dependent steps stopped.")
            raise
        self.event(command, "completed", "Command returned success; item verification follows.")

    def finish(self):
        try:
            after = audit()
        except RuntimeError as error:
            after = {"error": str(error)}
        (self.directory / "after.json").write_text(json.dumps(after, indent=2) + "\n")
        lines = ["# Your OmarchyPlus setup", "", "## Results", ""]
        for event in self.events:
            lines += [f"- **{event['status']}** `{event['action']}` — {event['detail']}"]
        lines += ["", "## Previous defaults", "", f"- Folders: `{self.before['folder_default']}`",
                  f"- Browser: `{self.before['browser_default']}`", "", "## Backups", "",
                  "`state.json` maps each changed file to its backup (null means the file was new).",
                  "Reinstall removed apps before restoring their old defaults. See the restore guide.", "",
                  "## Next steps", "", "Log out and back in after a file-manager replacement. This releases old D-Bus owners and reloads file pickers.",
                  "Check folder links, both file-manager shortcuts, a browser file upload, and Show in folder.",
                  "Sign in to Steam/Tailscale if selected. Bazaar manages Flatpaks; Update Center covers other update sources.",
                  "", f"Guide: {ROOT / 'docs/START-HERE.md'}", f"Restore: {ROOT / 'docs/RESTORE.md'}", "",
                  "Disk snapshots are in state.json and after.json. They include concurrent system activity; no speed gain is claimed."]
        report = self.directory / "YOUR-SETUP.md"
        report.write_text("\n".join(lines) + "\n")
        print(f"\nReport and backups: {self.directory}")
        return report


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def remove_packages(run, packages):
    if not packages:
        return
    # -R never recursively removes dependencies; pacman still checks dependencies.
    preview = query("pacman", "-Rp", "--print-format", "%n", "--", *packages)
    require(preview.returncode == 0, "Removal dependency check failed: " + preview.stderr.strip())
    require(set(preview.stdout.splitlines()) == set(packages), "Removal preview differs from selected packages.")
    run.command("sudo", "pacman", "-R", "--", *packages)
    require(all(not installed(p) for p in packages), "Package removal did not complete.")


def dolphin_preflight():
    require((config_home() / "hypr/hyprland.lua").is_file(), "Dolphin migration requires Omarchy's Lua Hyprland configuration.")
    require(os.environ.get("HYPRLAND_INSTANCE_SIGNATURE"), "Run the Dolphin migration inside your Hyprland desktop session.")
    errors = query("hyprctl", "configerrors")
    require(errors.returncode == 0 and not errors.stdout.strip(), "Fix existing Hyprland config errors before migrating.")
    bindings = config_home() / "hypr/bindings.lua"
    replace_block(bindings.read_text() if bindings.exists() else "")
    for name in ("folio", "omarchyplus-files-cwd"):
        path = Path.home() / ".local/bin" / name
        if path.exists() or path.is_symlink():
            require(not path.is_symlink() and "# Managed by OmarchyPlus" in path.read_text(), f"Existing custom launcher needs review: {path}")
    # Read portal configs before any installation/default changes, so malformed
    # existing preferences don't leave an avoidable half-migration.
    for name in ("portals.conf", "hyprland-portals.conf"):
        path = config_home() / "xdg-desktop-portal" / name
        portal_config(path.read_text() if path.exists() else "")


def setup_dolphin(run):
    dolphin_preflight()
    run.command("omarchy", "pkg", "add", "dolphin", "xdg-desktop-portal-gtk")
    require(installed("dolphin") and installed("xdg-desktop-portal-gtk"), "Dolphin or GTK file picker was not installed.")
    require(Path("/usr/share/applications/org.kde.dolphin.desktop").is_file(), "Dolphin desktop entry is missing.")
    require(Path("/usr/share/xdg-desktop-portal/portals/gtk.portal").is_file(), "GTK portal is missing.")
    run.backup(config_home() / "mimeapps.list")
    for desktop in os.environ.get("XDG_CURRENT_DESKTOP", "").lower().split(":"):
        if desktop and desktop.replace("-", "").isalnum():
            run.backup(config_home() / f"{desktop}-mimeapps.list")
    run.command("xdg-mime", "default", "org.kde.dolphin.desktop", "inode/directory")
    require(query("xdg-mime", "query", "default", "inode/directory").stdout.strip() == "org.kde.dolphin.desktop", "Folder default did not change; Folio retained.")
    local_bin = Path.home() / ".local/bin"
    run.write(local_bin / "folio", '''#!/bin/sh
# Managed by OmarchyPlus: compatibility for Omarchy launch helpers, not Folio.
case "${1-}" in
  chooser|--chooser) echo 'Use the GTK file-picker portal; log out and back in.' >&2; exit 1 ;;
esac
exec /usr/bin/dolphin "$@"
''', executable=True)
    run.write(local_bin / "omarchyplus-files-cwd", '''#!/bin/sh
# Managed by OmarchyPlus
directory=$(omarchy-cmd-terminal-cwd) || exit 1
exec /usr/bin/dolphin "${directory:-$HOME}"
''', executable=True)
    require(shutil.which("folio") == str(local_bin / "folio"), "~/.local/bin must precede /usr/bin in PATH. Folio retained; see report.")
    environment = query("systemctl", "--user", "show-environment")
    session_path = next((line[5:] for line in environment.stdout.splitlines() if line.startswith("PATH=")), "")
    require(environment.returncode == 0 and shutil.which("folio", path=session_path) == str(local_bin / "folio"),
            "The desktop service PATH must resolve ~/.local/bin/folio. Folio retained; update your session PATH and log in again.")
    bindings = config_home() / "hypr/bindings.lua"
    run.write(bindings, replace_block(bindings.read_text() if bindings.exists() else ""))
    for name in ("portals.conf", "hyprland-portals.conf"):
        path = config_home() / "xdg-desktop-portal" / name
        run.write(path, portal_config(path.read_text() if path.exists() else ""))
    run.write(data_home() / "dbus-1/services/org.freedesktop.FileManager1.service", '''[D-BUS Service]
Name=org.freedesktop.FileManager1
Exec=/usr/bin/dolphin --daemon
SystemdService=plasma-dolphin.service
''')
    run.command("hyprctl", "reload")
    errors = query("hyprctl", "configerrors")
    require(errors.returncode == 0 and not errors.stdout.strip(), "Hyprland rejected the bindings. Restore their backup; Folio retained.")
    bindings_state = query("hyprctl", "-j", "binds")
    require(bindings_state.returncode == 0, "Cannot verify active file-manager shortcuts; Folio retained.")
    active = json.loads(bindings_state.stdout)
    for mask, command in ((65, "dolphin"), (73, "omarchyplus-files-cwd")):
        matching = [binding for binding in active if binding.get("key", "").upper() == "F" and binding.get("modmask") == mask]
        require(len(matching) == 1 and command in matching[0].get("arg", ""),
                "File-manager shortcuts were not applied uniquely. Check your Lua config; Folio retained.")
    if installed("folio"):
        remove_packages(run, ["folio"])
    run.event("dolphin", "verified", "Dolphin is the folder default; Folio package removed; shortcuts and portal configured. Log out/in to finish session activation.")


def setup_app(run, name):
    if name == "dolphin":
        setup_dolphin(run)
    elif name == "libreoffice":
        if installed("libreoffice-fresh") or installed("libreoffice-still") or any(
                query("flatpak", "info", scope, "org.libreoffice.LibreOffice").returncode == 0
                for scope in ("--user", "--system")):
            run.event(name, "verified", "LibreOffice already installed; no duplicate added.")
            return
        run.command("omarchy", "pkg", "add", "libreoffice-fresh")
        require(installed("libreoffice-fresh"), "LibreOffice installation did not complete.")
    elif name == "bazaar":
        if not installed("flatpak"):
            run.command("omarchy", "pkg", "add", "flatpak")
        if any(query("flatpak", "info", scope, BAZAAR).returncode == 0 for scope in ("--user", "--system")):
            run.event(name, "verified", "Bazaar already installed; no duplicate added.")
            return
        run.command("flatpak", "remote-add", "--user", "--if-not-exists", "flathub", "https://dl.flathub.org/repo/flathub.flatpakrepo")
        remotes = query("flatpak", "remotes", "--user", "--columns=name,url")
        sources = [line.split() for line in remotes.stdout.splitlines()]
        require(remotes.returncode == 0 and any(len(row) == 2 and row[0] == "flathub" and row[1].rstrip("/") == "https://dl.flathub.org/repo" for row in sources),
                "The user flathub remote does not point to the expected Flathub URL; review it before installing Bazaar.")
        run.command("flatpak", "install", "--user", "flathub", BAZAAR)
        require(query("flatpak", "info", "--user", BAZAAR).returncode == 0, "Bazaar installation did not complete.")
    elif name == "brave":
        run.backup(config_home() / "mimeapps.list")
        if not installed("brave-bin"):
            run.command("omarchy", "install", "browser", "brave")
        require(installed("brave-bin"), "Standard Brave was not installed.")
        run.command("omarchy", "default", "browser", "brave")
        require(query("omarchy", "default", "browser").stdout.strip() == "brave", "Brave did not become the default.")
    elif name == "steam":
        if not installed("steam"):
            run.command("omarchy", "install", "gaming", "steam")
        require(installed("steam"), "Steam installation did not complete.")
    elif name == "tailscale":
        run.command("omarchy", "install", "service", "tailscale")
        require(installed("tailscale") and query("systemctl", "is-active", "tailscaled").returncode == 0, "Tailscale service is not active.")
        status = query("tailscale", "status", "--json")
        require(status.returncode == 0 and json.loads(status.stdout).get("BackendState") == "Running", "Tailscale still needs authentication.")
    elif name in PLUGINS:
        plugin_id, url = PLUGINS[name]
        manifest = config_home() / "omarchy/plugins" / plugin_id / "manifest.json"
        if manifest.exists():
            require(json.loads(manifest.read_text()).get("id") == plugin_id, "Existing plugin ID mismatch.")
            run.command("omarchy", "plugin", "enable", plugin_id)
        else:
            run.command("omarchy", "plugin", "add", url, "--enable")
        require(manifest.is_file(), f"Plugin installation did not complete: {plugin_id}")
        plugins = query("omarchy", "plugin", "list", "--json")
        require(plugins.returncode == 0, "Could not verify plugin enabled state.")
        require(any(item.get("id") == plugin_id and item.get("enabled") for item in json.loads(plugins.stdout)),
                f"Plugin is installed but not enabled: {plugin_id}")
    run.event(name, "verified", APPS[name])


def open_document(path):
    print(f"Guide: {path}")
    if os.environ.get("WAYLAND_DISPLAY") or os.environ.get("DISPLAY"):
        try:
            subprocess.Popen(["xdg-open", str(path)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        except OSError:
            print("Open the file above in your editor.")


def confirm(text):
    return input(text + " [y/N] ").strip().lower() in ("y", "yes")


def apply_selection(apps, packages):
    require(sys.stdin.isatty(), "Apply requires an interactive terminal for confirmations and sudo.")
    require(os.geteuid() != 0, "Run as your regular desktop user, not root.")
    require(shutil.which("omarchy") and shutil.which("pacman"), "Omarchy and pacman are required.")
    if not confirm("Apply this selection? Package managers may ask for confirmation too."):
        print("Cancelled; no changes made.")
        return 0
    state_dir = data_home() / "omarchyplus"
    state_dir.mkdir(parents=True, exist_ok=True)
    with (state_dir / "setup.lock").open("w") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise RuntimeError("Another OmarchyPlus setup is running.") from None
        run = Run()
        failed = False
        try:
            for app in apps:
                setup_app(run, app)
            targets = [p for p in packages if installed(p)]
            if "nautilus" in targets:
                require(installed("dolphin") and query("xdg-mime", "query", "default", "inode/directory").stdout.strip() == "org.kde.dolphin.desktop", "Make Dolphin the folder default before removing Nautilus.")
            remove_packages(run, targets)
            for package in packages:
                run.event(package, "removed" if package in targets else "skipped", REMOVABLE[package])
        except (OSError, RuntimeError, ValueError, subprocess.CalledProcessError, KeyboardInterrupt) as error:
            failed = True
            run.event("setup", "failed", str(error) or "Interrupted. Partial changes may remain.")
            print(f"Stopped: {error}", file=sys.stderr)
        finally:
            report = run.finish()
            open_document(report)
        return 1 if failed else 0


def main(argv=None):
    parser = argparse.ArgumentParser(description="OmarchyPlus: beginner setup and explicit Omabloat cleanup.")
    sub = parser.add_subparsers(dest="command")
    sub.add_parser("audit", help="Read-only installed apps, defaults, and cleanup candidates")
    sub.add_parser("guide", help="Open the beginner Markdown guide")
    sub.add_parser("report", help="Original sectioned, read-only Omabloat report")
    scan = sub.add_parser("scan", help="Check bloat: read-only duplicate, age, and storage review")
    scan.add_argument("--paths", nargs="+", type=Path, help="Folders to scan (default: your Downloads folder)")
    scan.add_argument("--days", type=int, default=90, help="Last-modified age threshold (default: 90)")
    scan.add_argument("--seconds", type=int, default=20, help="File-scan time budget (default: 20)")
    scan.add_argument("--json", action="store_true", help="Print all findings as JSON")
    scan.add_argument("--files-only", action="store_true", help="Skip package/cache/journal queries")
    setup = sub.add_parser("setup", help="Guided setup; no changes without confirmation")
    setup.add_argument("--apps", nargs="+", choices=APPS)
    setup.add_argument("--dry-run", action="store_true", help="Print the selection without writes or launches")
    cleanup = sub.add_parser("cleanup", help="Preview optional removals; no blanket debloat")
    cleanup.add_argument("--packages", nargs="+", required=True, choices=REMOVABLE)
    cleanup.add_argument("--apply", action="store_true")
    arguments = list(sys.argv[1:] if argv is None else argv)
    args = parser.parse_args(arguments or ["scan"])
    try:
        if args.command == "audit":
            print(json.dumps(audit(), indent=2))
            return 0
        if args.command == "guide":
            open_document(ROOT / "docs/START-HERE.md")
            return 0
        if args.command == "report":
            return subprocess.run(["bash", str(ROOT / "find-omarchy-bloat.sh")], check=False).returncode
        if args.command == "scan":
            from bloat_scan import scan_files, system_review, render, run_query
            require(args.days > 0 and 0 < args.seconds <= 300, "Use positive days and a time budget of 1–300 seconds.")
            roots = args.paths
            if not roots:
                downloads = run_query("xdg-user-dir", "DOWNLOAD")
                folder = Path(downloads['output']) if downloads['returncode'] == 0 and downloads['output'] else Path.home() / 'Downloads'
                require(folder.is_absolute() and folder != Path.home(), "Downloads is not configured as a separate folder. Choose folders with --paths.")
                roots = [folder]
            report = {"files": scan_files(roots, days=args.days, seconds=args.seconds)}
            if not args.files_only:
                report['system'] = system_review()
            print(json.dumps(report, indent=2) if args.json else render(report))
            return 0
        if args.command == "setup":
            apps = list(dict.fromkeys(args.apps or RECOMMENDED))
            if not args.dry_run:
                require(sys.stdin.isatty(), "Setup requires a terminal; use --dry-run for preview.")
                open_document(ROOT / "docs/START-HERE.md")
                if args.apps is None:
                    apps = [name for name in RECOMMENDED + ["tailscale"] if confirm(f"{name}: {APPS[name]}")]
            for name in apps:
                print(f"{name}: {APPS[name]}")
            if not apps:
                print("Nothing selected.")
                return 0
            return 0 if args.dry_run else apply_selection(apps, [])
        packages = list(dict.fromkeys(args.packages))
        for name in packages:
            print(f"Remove {name}: {REMOVABLE[name]}")
        print("Only selected packages are removed; dependencies and personal files are kept.")
        return apply_selection([], packages) if args.apply else 0
    except (OSError, RuntimeError, ValueError, KeyboardInterrupt, EOFError) as error:
        print(f"OmarchyPlus: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
