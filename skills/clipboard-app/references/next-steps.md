# Adding things later

Add one thing at a time, and only after the user ran into the need. Most long feature lists come from other products, not from a person's day. The first wishes are usually tiny.

For every change: say in one line where it will appear and what it does, get a yes, build, add a check to `SelfTest.swift` if it is logic, let the user try it, write the result into `MY-CLIPBOARD.md`.

| Wish | How | Watch out |
|---|---|---|
| Every normal paste without formatting | `cleanShortCopies` does it for short lines and links. For longer texts macOS has Cmd+Option+Shift+V in most apps | Do not clean every copy. It would break copying tables and formatted text elsewhere |
| Colours as swatches, or without the # | Recognise one colour code in `picture` in `PanelView.swift`, add "Copy without #" as a visible button | A printing colour (CMYK) on screen is only a guess, mark it |
| Only one client or project visible, for screen sharing | A column for the client, filtered in `Store.find`, the one place all lists come from | Forget the client at every start, hide the names of the others too |
| Other language | Translate `Sources/Words.swift`, nothing else | Rebuild affects the auto-paste permission |
| Paste several things in order | Mark entries in the window, then put the next one on the clipboard after each paste | Offer it only to people who fill in forms. Advance by the shortcut, the app cannot see a paste happen |
| Copy several, paste as one | Mark entries, join with a line break, put back as one text | Ask for the separator |
| Export to a text file | Menu item, `NSSavePanel`, one entry per block with app and date | Leaves the protected folder. Say so |
| Screenshots as files | Let the user pick one folder, watch only that one | They never touch the clipboard. File names depend on the system language, so use the mark macOS puts on them (`kMDItemIsScreenCapture`), not the name. Cheaper first: Ctrl added to the screenshot shortcut puts the picture on the clipboard |
| Search inside images | Apple's Vision framework, on the Mac, at capture, in the background | Text from a screenshot can hold secrets. Run it through `Secrets.looksSecret` |
| Keep formatting | Store RTF or HTML next to the plain text and remember which one it was | Plain stays the default. Compare by plain text |
| Shortcut for one saved text | A second `HotKey` with its own ID. The handler must then read the ID from the event | Each global shortcut is taken away from every other app. Two or three at most |
| Panel at the notch or screen edge | Only for people who use the mouse on the built-in screen | Needs more rounds than any other visible part. Use `safeAreaInsets.top`, not the menu bar height. Do not open on hover over the notch itself. "Mouse left" events get lost, check the real position. Nothing to see with the lid closed |
| Text shortcuts while typing | Advise against it | The app would have to read every key press |
| Sync between Macs, sharing | Advise an existing app | Needs an Apple developer account, encryption and two devices to test |
| Give the app to a friend | They run this skill themselves | Without a paid Apple account and notarization, macOS warns or blocks when others open it. Building on your own Mac avoids that |
