#!/usr/bin/env bash
# Adapted from TopGoy333/omabloat (MIT): read-only, sectioned report.
# Usage: ./find-omarchy-bloat.sh [--verbose] [--space-only]

set -euo pipefail

VERBOSE=0
SPACE_ONLY=0
DU_DEPTH=1

# Match the original report preview; keep redirected output free of ANSI codes.
BLUE='' YELLOW='' GREEN='' DIM='' RESET=''
if [[ -t 1 && -z ${NO_COLOR+x} && ${TERM:-dumb} != dumb ]]; then
    BLUE=$'\e[1;36m' YELLOW=$'\e[33m' GREEN=$'\e[32m'
    DIM=$'\e[90m' RESET=$'\e[0m'
fi
heading() { printf '\n%s%s%s\n%s%s%s\n' "$BLUE" "$1" "$RESET" "$DIM" '─────────────────────────────────────────────────────────────' "$RESET"; }
found() { printf '%s%s%s\n' "$YELLOW" "$1" "$RESET"; }

while [[ $# -gt 0 ]]; do
    case "$1" in
        --verbose) VERBOSE=1; shift ;;
        --space-only) SPACE_ONLY=1; shift ;;
        *) echo "Unknown option: $1"; exit 1 ;;
    esac
done

if [[ $VERBOSE -eq 1 ]]; then DU_DEPTH=2; fi

# Omarchy-specific preinstall packages (from base.packages + common additions)
OMARCHY_BLOAT=(
    # Optional media/graphics apps
    kdenlive obs-studio pinta xournalpp evince document-viewer

    # Communication web-apps (Chromium-based)
    chromium cliamp

    # Optional Omarchy utilities
    aether

    # Optional services
    docker docker-buildx docker-compose lazydocker moonlight-qt
)

# Web app .desktop files typically found in user dirs
WEB_APPS=(
    "Basecamp.desktop" "ChatGPT.desktop" "Discord.desktop"
    "Figma.desktop" "GitHub.desktop" "HEY.desktop"
    "Google Contacts.desktop" "Google Maps.desktop" "Google Messages.desktop"
    "Google Photos.desktop" "WhatsApp.desktop" "X.desktop" "YouTube.desktop"
    "Zoom.desktop"
)

echo "╔══════════════════════════════════════════════════════════╗"
echo "║  Omarchy Bloatware Detection Report                      ║"
echo "╚══════════════════════════════════════════════════════════╝"
echo "Read-only · Installed does not mean unused."

# 1. Check installed packages against bloat list
heading "📦 Checking optional preinstalled packages..."

BLOAT_FOUND=0
for pkg in "${OMARCHY_BLOAT[@]}"; do
    if pacman -Q "$pkg" >/dev/null 2>&1; then
        found "[FOUND] $pkg"
        BLOAT_FOUND=1
    fi
done

if [[ $BLOAT_FOUND -eq 0 ]]; then
    echo "No optional package candidates detected."
else
    echo ""
fi

# 2. Check for web app .desktop files (indicates installed web apps)
heading "🌐 Checking for web app launchers..."

WEB_FOUND=0
for desktop in "${WEB_APPS[@]}"; do
    if [[ -f "$HOME/.local/share/applications/$desktop" ]]; then
        found "[FOUND] $desktop → opens Chromium-based web app"
        WEB_FOUND=1
    fi
done

if [[ $WEB_FOUND -eq 0 ]]; then
    echo "No web app launchers detected."
else
    echo ""
fi

# 3. Disk usage by top directories (spot common bloat)
heading "💾 Top disk consumers in home directory:"

if command -v du &>/dev/null; then
    # Limit output to avoid overwhelming, focus on large dirs
    timeout 20 du -h --max-depth="$DU_DEPTH" "$HOME" 2>/dev/null | sort -rh | sed -n '1,10p' || echo "Partial home scan (some folders inaccessible or time limit reached)."
fi
echo ""

# 4. Dependency-installed packages no longer required by another package
heading "🗑️  Orphaned/unneeded packages:"

if command -v pacman &>/dev/null; then
    ORPHANS=$(pacman -Qdtq 2>/dev/null || echo "")
    if [[ -n "$ORPHANS" ]]; then
        echo "$ORPHANS" | while read -r pkg; do
            # Filter out known useful orphans (cache, etc.)
            case "$pkg" in
                cache|gpg-keys-*|pacman-db) continue ;;
            esac
            found "[ORPHAN] $pkg"
        done
    else
        echo "No orphaned packages found."
    fi
fi
echo ""

# 5. List graphical utilities without assuming they are unused
heading "🖥️  Installed graphical utilities:"

GUI_UTILS=(nautilus disktree-bin gnome-disk-utility)
for util in "${GUI_UTILS[@]}"; do
    if command -v "$util" &>/dev/null; then
        found "[INSTALLED] $util (graphical utility)"
    fi
done
echo ""

# 6. Space usage by specific bloatware candidates
if [[ $SPACE_ONLY -eq 1 ]]; then
    heading "📊 Space used by potential bloatware:"

    for pkg in "${OMARCHY_BLOAT[@]}"; do
        if pacman -Q "$pkg" >/dev/null 2>&1; then
            # Get package size from pacman database
            PKG_SIZE=$(pacman -Qi "$pkg" 2>/dev/null | grep "Installed Size" | awk '{print $4, $5}' || echo "?")
            if [[ "$PKG_SIZE" != "?" && "$PKG_SIZE" != "" ]]; then
                echo "$pkg: $PKG_SIZE"
            fi
        fi
    done

    # Check web apps in Chromium profile
    CHROMIUM_PROFILE="$HOME/.config/chromium/Default"
    if [[ -d "$CHROMIUM_PROFILE" ]]; then
        PROFILE_SIZE=$(du -sh "$CHROMIUM_PROFILE" 2>/dev/null | cut -f1 || echo "?")
        echo "Chromium profile: $PROFILE_SIZE"
    fi

    # Check .local/share for web app data
    WEB_DATA_DIR="$HOME/.local/share"
    if [[ -d "$WEB_DATA_DIR" ]]; then
        du -h --max-depth=1 "$WEB_DATA_DIR" 2>/dev/null | sort -rh | sed -n '1,5p' || true
    fi

    echo ""
fi

# Suggestions only; this script never invokes cleanup.
heading "📋 Recommendations:"
printf '%s%s%s\n' "$GREEN" '- Review the listed apps and folders; keep anything you use.' "$RESET"
if [[ $BLOAT_FOUND -gt 0 ]]; then
    printf '%s%s%s\n' "$GREEN" '- Remove only unwanted apps via Omarchy menu → Remove → Package.' "$RESET"
fi
if [[ $WEB_FOUND -gt 0 ]]; then
    printf '%s%s%s\n' "$GREEN" '- Review unused web apps in Omarchy menu → Remove → Web app.' "$RESET"
fi
printf '%s%s%s\n' "$GREEN" '- Orphaned packages can still be useful; review them individually.' "$RESET"
echo ""
echo "No files, packages, or caches were changed. No report was saved."
echo "═══════════════════════════════════════════════════════════"
