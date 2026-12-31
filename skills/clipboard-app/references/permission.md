# Auto-paste and the permission behind it

Read this before you set `"enter": "paste"`, and whenever "Enter does nothing".

## What happens
To paste for the user, the app presses Cmd+V. macOS allows that only with the Accessibility permission, which would also let an app control other apps. Say that plainly. Without it the entry is still on the clipboard and Cmd+V works, so copy only is a complete choice, not a broken one. Company Macs may block the permission.

## Why it breaks after a rebuild
macOS remembers the app by its signature. The default signature here is a throwaway one, and it is different for every build. After a rebuild the switch in System Settings can still look on while pasting does nothing. It looks like a bug in the paste code, and it is not.

`build.sh` clears the old entry in this case and prints a note, also if the clearing failed. The user then clicks "Auto-paste: off, click to enable" in the menu and flips the switch again.

## Keep it stable with a certificate
Do this before the first permission request if the user wants auto-paste and expects to keep changing the app. Changes to `settings.json` need no rebuild, so someone who never touches the code can skip it.

1. Look for an existing one: `security find-identity -v -p codesigning`. An "Apple Development" line works. Take its 40 character code. The line can hold the user's name or mail address, so do not copy it into notes.
2. None there? The user makes one, it is free and stays on the Mac: Keychain Access, menu Certificate Assistant, Create a Certificate. Name `My Clipboard Signing`, type Self Signed Root, certificate type Code Signing. List it with `security find-identity -p codesigning` (without `-v`, because macOS does not call it trusted).
3. Put the code into `SIGN_IDENTITY` in `app.conf`. Do not install yet, that happens at the end of step 3 of the skill, after the settings are written. During that build macOS may ask once for access to the key, the user picks Always Allow.
4. After the install, give the permission, then test the claim: rebuild once and paste again. We expect it to survive because the signature now names the certificate and no longer the exact build. Tell the user it is proven only after this test on their Mac.

Never change `BUNDLE_ID` afterwards.

## Giving the permission
The app never asks at launch. The user picks an entry, sees one explanation inside the window and clicks Allow, or uses the menu. macOS then lists the app under System Settings, Privacy & Security, Accessibility. If the menu still says off after the switch is on, quit and open the app once.

## Repair, in this order
1. Is it the installed copy, and only one? `./build.sh status`
2. Menu says "Auto-paste: off"? Then only the permission is missing.
3. Quit the app, run `tccutil reset Accessibility <bundle ID>`, open it, click the menu line again.
4. Menu says on, still nothing appears: does Cmd+V by hand work in that field? If yes, the other app needs longer to get its text field back. Raise the 0.12 seconds in `PanelModel.swift` to 0.25. If the window was opened with a click on the Dock icon, auto-paste is skipped. Use the shortcut.
