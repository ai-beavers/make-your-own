#!/bin/bash
# Builds, tests, installs and starts the app. No Xcode project, no Apple account, no network.
#
#   ./build.sh check            build and test, install nothing
#   ./build.sh pictures         draw the windows with invented entries, all in one file: windows.png
#   ./build.sh install          test, put it into ~/Applications, replace the running copy and start it
#   ./build.sh place            the same without starting it, the user double-clicks it (for sessions without a screen)
#   ./build.sh demo saved       open the window with invented entries (compact, detailed or saved)
#   ./build.sh shortcut ctrl+option+v     is this shortcut free?
#   ./build.sh settings         does settings.json have a mistake?
#   ./build.sh import file.json           add saved texts: [{"name": "...", "text": "..."}]
#   ./build.sh status           is it running, from where, which build
#   ./build.sh uninstall        remove the app, keep the history (add --with-history to delete that too)
set -euo pipefail
cd "$(dirname "$0")"
source ./app.conf

[[ "$(uname)" == "Darwin" ]] || { echo "This builds a Mac app and runs only on a Mac."; exit 1; }
[[ "$BUNDLE_ID" =~ ^[A-Za-z0-9-]+(\.[A-Za-z0-9-]+)+$ ]] || { echo "BUNDLE_ID in app.conf must look like local.my-clipboard"; exit 1; }
[[ -n "$APP_NAME" && "$APP_NAME" != */* && "$APP_NAME" != .* ]] || { echo "APP_NAME in app.conf is empty or has a slash or a leading dot"; exit 1; }

BUILT="build/$APP_NAME.app"
INSTALLED="$HOME/Applications/$APP_NAME.app"
PROGRAM="Contents/MacOS/ClipboardApp"
DATA="$HOME/Library/Application Support/$BUNDLE_ID"

# Process numbers of the installed app, matched by full path so no other app is ever touched.
running() { { ps -axo pid=,command= 2>/dev/null || true; } | awk -v p="$INSTALLED/$PROGRAM" '{pid=$1; sub(/^ *[0-9]+ /,""); if (index($0 " ",p " ")==1) print pid}'; }

# A different app with the same name is never stopped, replaced or removed.
must_be_ours() {
  [[ -e "$INSTALLED" ]] || return 0
  [[ "$(plutil -extract CFBundleIdentifier raw "$INSTALLED/Contents/Info.plist" 2>/dev/null)" == "$BUNDLE_ID" ]] ||
    { echo "$INSTALLED is a different app. Nothing was changed. Check APP_NAME and BUNDLE_ID in app.conf."; exit 1; }
}

stop_app() {
  local pids; pids="$(running)"
  [[ -z "$pids" ]] && return 0
  kill $pids 2>/dev/null || true
  for _ in {1..30}; do [[ -z "$(running)" ]] && return 0; sleep 0.1; done
  echo "The old copy does not quit. Quit it from its menu, then run this again."; exit 1
}

build() {
  xcode-select -p >/dev/null 2>&1 || { echo "Apple's free Command Line Tools are missing. Run: xcode-select --install"; exit 1; }
  rm -rf "$BUILT"; mkdir -p "$BUILT/Contents/MacOS"
  echo "Building..."
  xcrun swiftc -O -swift-version 5 -target "$(uname -m)-apple-macosx14.0" -module-cache-path build/cache \
    Sources/*.swift -o "$BUILT/$PROGRAM"
  local plist="$BUILT/Contents/Info.plist"
  plutil -create xml1 "$plist"
  set_key() { plutil -replace "$1" "$2" "$3" "$plist"; }
  set_key CFBundleIdentifier -string "$BUNDLE_ID"
  set_key CFBundleName -string "$APP_NAME"
  set_key CFBundleDisplayName -string "$APP_NAME"
  set_key CFBundleExecutable -string ClipboardApp
  set_key CFBundlePackageType -string APPL
  mkdir -p "$BUILT/Contents/Resources"
  "$BUILT/$PROGRAM" --icon "$BUILT/Contents/Resources/app.icns" || { echo "The app icon could not be made."; exit 1; }
  set_key CFBundleIconFile -string app
  set_key CFBundleShortVersionString -string 1.0
  set_key CFBundleVersion -string "$(date +%Y%m%d%H%M%S)"
  set_key BuildTime -string "$(date '+%Y-%m-%d %H:%M')"
  set_key LSMinimumSystemVersion -string 14.0
  set_key LSUIElement -bool true
  set_key NSHighResolutionCapable -bool true
  codesign --force --sign "${SIGN_IDENTITY:--}" "$BUILT" 2>/dev/null ||
    { echo "Signing failed. Check SIGN_IDENTITY in app.conf, or leave it empty."; exit 1; }
  local result=0; "$BUILT/$PROGRAM" --self-test || result=$?
  TESTED=yes
  if [[ $result == 3 ]]; then
    TESTED=no; echo "Built. Tell the user that copying and pasting was not tested yet."; return 0
  fi
  [[ $result == 0 ]] || exit 1
  # Three starts in a row: a crash at launch often shows only sometimes.
  for _ in 1 2 3; do "$BUILT/$PROGRAM" --start-check >/dev/null || { echo "The app does not start."; exit 1; }; done
  echo "Starts cleanly, three times in a row."
}

# Pictures or an import from yesterday's build would mislead.
build_if_changed() { [[ -x "$BUILT/$PROGRAM" && -z "$(find Sources app.conf -newer "$BUILT/$PROGRAM")" ]] || build; }

status() {
  local pids count; pids="$(running)"; count="$(echo "$pids" | grep -c . || true)"
  [[ -d "$INSTALLED" ]] || { echo "Not installed."; return 1; }
  echo "Installed: $INSTALLED, build $(plutil -extract BuildTime raw "$INSTALLED/Contents/Info.plist")"
  echo "Running copies: $count"
  [[ "$count" == 1 ]]
}

# Everything up to a finished app in ~/Applications, not started.
put_in_place() {
  build
  must_be_ours
  "$BUILT/$PROGRAM" --check-settings
}

case "${1:-help}" in
  check) build ;;
  pictures)
    build_if_changed
    rm -rf build/pictures windows.png yours.png
    "$BUILT/$PROGRAM" --pictures build/pictures
    cp build/pictures/windows.png .
    [[ ! -f build/pictures/yours.png ]] || cp build/pictures/yours.png .
    echo "One picture with all windows for the user: $PWD/windows.png"
    [[ ! -f yours.png ]] || echo "With their settings: $PWD/yours.png"
    echo "Each one alone in build/pictures: $(ls build/pictures | tr '\n' ' ')" ;;
  demo)
    build_if_changed
    echo "Invented entries, private clipboard, nothing is saved. Quit it from the menu bar icon or with Ctrl+C here."
    "$BUILT/$PROGRAM" --demo "${2:-compact}" ;;
  shortcut)
    build_if_changed
    "$BUILT/$PROGRAM" --check-shortcut "${2:?Which shortcut? For example ctrl+option+v}" ;;
  import)
    build_if_changed
    "$BUILT/$PROGRAM" --import-saved "${2:?Which file?}" ;;
  settings)
    build_if_changed
    "$BUILT/$PROGRAM" --check-settings ;;
  status) status ;;
  place)
    put_in_place
    stop_app
    mkdir -p "$HOME/Applications"
    rm -rf "$INSTALLED"
    ditto "$BUILT" "$INSTALLED"
    echo "Ready: $INSTALLED. Not started. The user opens it with a double click."
    ps -axo pid= >/dev/null 2>&1 || echo "Running apps cannot be seen from here. If an older copy is open, the user quits it first." ;;
  install)
    put_in_place
    [[ $TESTED == yes ]] || { echo "Nothing was installed: this session has no clipboard. Use: ./build.sh place"; exit 1; }
    stop_app
    if [[ -z "$SIGN_IDENTITY" && -d "$INSTALLED" && "$(plutil -extract enter raw "$DATA/settings.json" 2>/dev/null)" == paste ]]; then
      # A throwaway signature changes with every build. The old switch would still look on and do nothing.
      if tccutil reset Accessibility "$BUNDLE_ID" >/dev/null 2>&1; then
        echo "NOTE: macOS forgets the auto-paste permission with this build. Click the app's menu, then \"Auto-paste: off\"."
      else
        echo "NOTE: The old auto-paste permission could not be cleared. Remove $APP_NAME by hand in System Settings, Privacy & Security, Accessibility, then allow it again."
      fi
    fi
    mkdir -p "$HOME/Applications"
    rm -rf "$INSTALLED"
    ditto "$BUILT" "$INSTALLED"
    open "$INSTALLED"
    for _ in {1..30}; do [[ -n "$(running)" ]] && break; sleep 0.1; done
    sleep 0.5
    status || { echo "It should run exactly once. Look at the lines above."; exit 1; }
    echo "Settings: $DATA/settings.json" ;;
  uninstall)
    must_be_ours
    stop_app
    rm -rf "$INSTALLED"
    tccutil reset Accessibility "$BUNDLE_ID" >/dev/null 2>&1 || true
    defaults delete "$BUNDLE_ID" >/dev/null 2>&1 || true
    if [[ "${2:-}" == "--with-history" ]]; then rm -rf "$DATA"; echo "App and history removed."
    else echo "App removed. The history is still in $DATA"; fi ;;
  *) sed -n '2,13p' "$0"; exit 1 ;;
esac
