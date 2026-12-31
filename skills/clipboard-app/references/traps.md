# Traps

First the symptoms, for when the user reports something. Then the rules the starter already follows, so a change does not undo them.

## "It does not work"

| The user says | Look here first | Fix |
|---|---|---|
| "Nothing changed after your update" | `./build.sh status`: is one copy running, and is the build time new? The menu shows it too | Run `./build.sh install` again. Do not touch code before this is settled |
| "The app did not start" | Is it running? A full menu bar next to a notch hides icons without any error | The shortcut works without the icon. So does opening the app again from Finder, or `dockIcon`. Fewer menu bar icons bring it back |
| "It pops up every time I log in" | macOS did not tell the app that it was started by the login | Harmless, Esc closes it. Remove the `panel.show()` for the start in `App.swift` if it annoys |
| "I picked something and Cmd+V does nothing" | Opened with a click on the Dock icon? | Click into the text field first. The app gives the place back to the app that was in front, but not every app puts the cursor back |
| "The shortcut does nothing" or opens something else | Two apps can hold the same shortcut and macOS reports no error to either | Change `shortcut`, reload, press it inside the apps the user works in |
| "Enter does nothing" | Press Cmd+V by hand. If that works, only the permission is missing | [permission.md](permission.md) |
| "The list stays empty" | Paused? Menu line about blocked reading? | macOS 15.4 and newer can block apps from reading copies: System Settings, Privacy & Security, "Paste from Other Apps". The page lists the app only after it tried once |
| "macOS keeps asking whether the app may paste" | Same page | Set the app to always allow |
| "One of my copies is missing" | The skipped lines in the menu give the reason. Two copies within half a second: only the last is kept | `allowLookalikesFrom` for that app, or explain the limit |
| "A password is in the list" | Right-click it, "Never save from ...". This deletes it and skips that app from now on | Not for a browser, it would skip everything copied there. For a browser extension there is no safe automatic rule, use Pause |
| "A window opened on the wrong screen" | How many screens, which one had the cursor? | `openOn` |
| "It pastes with a grey box or another font" | Pasted directly, not through the window? | `cleanShortCopies` |
| "A word lost its bold or its link" | `cleanShortCopies` is on | Switch it off in the menu |
| "Strange characters or a wrong letter is pasted" | Which keyboard layout? | The key is looked up in the active layout in `Keys.swift`. Start there |
| "The settings are ignored" or "it stopped saving after a restart" | `./build.sh settings` and the menu name the mistake | Fix it, then "Reload settings". A text editor may have turned straight quotes into curly ones |

## What the secret filter cannot do
Tell the user this in plain words before they rely on it.
- Good password apps mark their copies, and those are skipped. Not every app does.
- macOS does not say who copied. The app only knows which app was in front. A password extension in a browser looks like the browser.
- One-time codes and ordinary passwords look like any other text. They get stored.
- A history file is a new place where a secret can sit. The app does not encrypt it. Other user accounts cannot open it, but other programs running under the same account can. FileVault helps against theft only if it is switched on and the Mac is locked or off.
- The history and the pictures are left out of Time Machine, only saved texts are in it. Tell people who keep things for long.
- The web address of a copy is stored with it. Addresses with a known kind of key, a login or a match of `skipText` in them are left out, other private links are not recognised.

## Rules behind the starter
Keep them when you change the code. The self test covers those marked with a star.

1. **Read a copy only after the counter stood still for one tick.*** Copying is not one step. Emptying the clipboard raises the counter, content and the "secret" mark follow. Reading too early loses copies or stores a password.
2. **Mark everything we put on the clipboard.*** Otherwise each paste comes back as a new copy and the list reorders itself.
3. **One copy has several formats.*** Files, then text, then image. Spreadsheet cells carry a picture, copied files carry their name as text.
4. **Compare by plain text.*** The same sentence from two apps is one row, with the date and source of the first copy.
5. **Pausing also skips what was copied during the pause.*** Do not catch up afterwards, also not when Resume comes a moment after the copy.
6. **Clipboard first, everything else after.*** If the paste fails, the user still has the text. Do not press Cmd+V if the clipboard or the app in front changed meanwhile.
7. **Explain a permission once, inside our own window.*** Popups at launch or after every click annoy people more than anything else.
8. **The window takes typing without activating the app.*** Otherwise the user's app loses its text field and the paste goes nowhere.
9. **Deleting removes the text from the history file and deletes both image files, never a file of the user.*** Older copies on the disk, in snapshots or in other backups may remain, so do not promise more.
10. **Thumbnails once at capture, off the main thread.** A large screenshot can be tens of megabytes as TIFF. Drawing originals in a list stutters.
11. **Unreadable settings are not default settings.** Keep the last working ones, or save and delete nothing.
12. **No clip content in logs, error messages or notes.**
13. **No real clipboard in tests.*** Tests on the real one fail at random because the user is copying at the same time, and they overwrite what the user just copied. If a test on the core path gets skipped as flaky, stop and repair the setup.
14. **Old Carbon call for the shortcut.** It works without a permission. The newer global monitors do not.
15. **Never fill a blank without the user seeing it.*** Show the finished text and the age of each copy. The last customer's number in it is worse than an empty blank.
16. **Change the user's clipboard only in the one case they switched on.*** Never for a marked secret, a skipped copy or during a pause: rewriting it would drop the mark that other apps rely on.
17. **While someone composes Japanese or Chinese, Enter belongs to the input method.** Check for marked text before using keys.

## New columns in the history
The user's history survives updates, so the table already exists. Add columns with `ALTER TABLE ... ADD COLUMN ... DEFAULT ...` guarded by `PRAGMA user_version`. `addColumns` in `Store.swift` shows how. Never delete the file to "fix" a change.
