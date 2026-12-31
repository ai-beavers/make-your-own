#!/bin/bash
# Looks at this Mac before the questions. Read-only, never looks at the clipboard, and has no network code of its own.
# The AI assistant reads what it prints (macOS version, language, screens, names of password and clipboard apps,
# company management), so these facts reach the AI service like everything else in the chat. Tell the user.
[[ "$(uname)" == "Darwin" ]] || { echo "NOT_A_MAC: this skill builds Mac apps only. See the section on Windows and Linux."; exit 2; }

echo "macOS: $(sw_vers -productVersion) on $(uname -m)"
[[ "$(sw_vers -productVersion | cut -d. -f1)" -ge 14 ]] || echo "  TOO OLD: the starter needs macOS 14 or newer."

if ! xcode-select -p >/dev/null 2>&1; then
  echo "Build tools: MISSING. The user runs: xcode-select --install (free, from Apple, a large download)"
elif swift="$(xcrun swiftc --version 2>&1 | grep -m1 "Swift version")"; then
  echo "Build tools: ready ($swift)"
else
  echo "Build tools: installed, but the compiler does not run. 'xcrun swiftc --version' says why, often an Xcode license that is not accepted yet."
fi

echo "Signing certificates that could keep permissions stable: $(security find-identity -v -p codesigning 2>/dev/null | grep -cE '^ +[0-9]+\)')"

if profiles status -type enrollment 2>/dev/null | grep -q "MDM enrollment: Yes"; then
  echo "Managed by a company or school: yes. Suggest asking IT, and offer to start paused."
else
  echo "Managed by a company or school: no sign of it"
fi

echo "Language: $(defaults read -g AppleLanguages 2>/dev/null | sed -n 's/[ ",]//g;2p')"
echo "Free disk: $(df -h "$HOME" | awk 'NR==2 {print $4}')"

osascript -l JavaScript -e '
  ObjC.import("AppKit");
  $.NSScreen.screens.js.map(function (s, i) {
    var f = s.frame.size, notch = s.safeAreaInsets.top > 0;
    return "Screen " + (i + 1) + ": " + s.localizedName.js + ", " + f.width + " x " + f.height + (notch ? ", has a notch" : "");
  }).join("\n")' 2>/dev/null || echo "Screens: could not be read"

# Apps by bundle ID, so renamed apps are found too. The list matches Secrets.swift in the starter.
known='^(com\.apple\.Passwords|com\.apple\.keychainaccess|com\.1password\.|com\.agilebits\.|com\.bitwarden\.|org\.keepassxc\.|com\.dashlane\.|com\.lastpass\.|in\.sinew\.Enpass|com\.nordsec\.nordpass|me\.proton\.pass|com\.keepersecurity\.|com\.roboform\.)'
passwords=""; clips=""
while IFS= read -r app; do
  id="$(plutil -extract CFBundleIdentifier raw "$app/Contents/Info.plist" 2>/dev/null)" || continue
  name="$(basename "$app" .app)"
  if grep -qiE "$known" <<<"$id"; then passwords+="  $name ($id), on the built-in skip list"$'\n'
  elif grep -qiE 'passw|vault|keepass|authenticator' <<<"$name $id"; then passwords+="  $name ($id), NOT on the list, add it to skipApps"$'\n'; fi
  if grep -qiE 'clip|paste|pasteboard' <<<"$name $id"; then clips+="  $name ($id)"$'\n'; fi
done < <(find /Applications /System/Applications "$HOME/Applications" -maxdepth 3 -name '*.app' -prune 2>/dev/null)
echo "Password apps found:"; printf '%s' "${passwords:-  none (browser extensions cannot be seen from here)
}"
echo "Apps with clip or paste in the name:"; printf '%s' "${clips:-  none (launchers with a clipboard history cannot be recognised by name)
}"
