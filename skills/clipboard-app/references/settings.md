# From answers to settings

All personal choices live in `~/Library/Application Support/<bundle ID>/settings.json`. The app reads it at start and on "Reload settings" in its menu. No rebuild is needed, which matters: a rebuild with a throwaway signature costs the user the auto-paste permission. Text size, how long copies stay, start at login and "Never save from ..." can also be changed by the user in the app. It writes them into the same file, so read the file before you change it.

Write only the keys that differ from the default. Create the folder and file before the first start, and run `./build.sh settings` after every change.

A mistake (broken JSON, unknown key, wrong value) never means "use the defaults", because that would drop the skip list and delete entries. The last working settings stay in use. If the app starts with a mistake in the file, it saves and deletes nothing until the file is fixed and reloaded.

| Key | Default | Values and effect |
|---|---|---|
| `shortcut` | `"ctrl+option+v"` | Opens and closes the window. Test with `./build.sh shortcut ...` |
| `enter` | `"copy"` | `"copy"`: the entry is on the clipboard, the user presses Cmd+V. `"paste"`: the app presses it, needs a permission |
| `layout` | `"compact"` | `"compact"` one line each, `"detailed"` two lines with app and time, `"saved"` saved texts left, recent right |
| `save` | `["text"]` | any of `"text"` (with links), `"images"`, `"files"` (stored as path, never the file itself) |
| `dockIcon` | `false` | `true`: an icon in the Dock, a click on it opens the window. Buttons with words replace the key hints. The shortcut still works. Leave `enter` on `"copy"` with it, auto-paste is not made for this way of opening |
| `textSize` | `13` | `11` to `30`. The window grows with it, from 16 on the grey text gets stronger. `18` is clearly large |
| `keepDays` | `30` | calendar days. `1` = only today, gone at midnight or when the Mac wakes up after it. `0` = until the user deletes it. Saved texts always stay |
| `cleanShortCopies` | `false` | `true`: one short line (up to 80 characters) or a link loses box, font and outer spaces right when it is copied, so a normal Cmd+V is clean too. Longer texts, table cells and pictures keep theirs. Also in the menu. See below |
| `keepImageDays` | `0` | the same for pictures only, for a full disk. `0` = as long as everything else |
| `maxEntries` | `0` | `0` = no limit |
| `maxImageMB`, `maxImagesTotalMB` | `20`, `500` | per image, and for all images together, at least `1`. `0` is a mistake here, not "no limit". A larger one is left out and only counted in the menu, so tell people who copy large pictures. Oldest go first. Kept images do not count and stay |
| `skipApps` | `[]` | bundle IDs whose copies are never stored, on top of the built-in password apps |
| `skipText` | `[]` | regular expressions. A text or file path that contains a match is not stored, it can still be pasted as usual. A page address with a match is left out. In JSON every backslash is written twice |
| `skipSecretLookalikes` | `true` | leaves out keys, tokens and card numbers |
| `allowLookalikesFrom` | `[]` | bundle IDs where that content check is off. After a very quick app switch it still applies |
| `iconClick` | `"menu"` | `"window"`: a click on the menu bar icon opens the window, right click shows the menu |
| `openOn` | `"active"` | `"mouse"`: open on the screen with the mouse pointer |
| `monospace` | `false` | fixed width letters in the list, good for code |
| `startAtLogin` | `false` | `true`: switched on once at the first start. After that the menu decides |
| `startPaused` | `false` | `true`: the app starts paused until the user clicks Resume for the first time |

Find a bundle ID: `osascript -e 'id of app "App Name"'`

Bank account numbers (IBAN) for `skipText`: `"\\b[A-Z]{2}\\d{2}(\\s?[A-Z0-9]{4}){2,7}(\\s?[A-Z0-9]{1,3})?\\b"`. Offer it to people who handle other people's payments. Someone who pays invoices wants to keep them. It can also catch a long code of the same shape, and it misses a number in small letters: say so.

## Clean pasting
What is picked in the window is always plain text. `cleanShortCopies` does the same for a direct Cmd+C, Cmd+V. Switch it on for people who paste numbers, names and links into mails or forms and complain about boxes and fonts. Leave it off for people who move formatted words or linked words between documents: a word in bold comes out plain, a linked word loses its link. It takes about half a second, a faster paste still has the formatting.

## Saved texts
"Edit saved texts…" in the menu, "Edit…" above the list or Cmd+E opens a window to add, change, order and delete them. Tell the user about it. An import replaces a text of the same name.

A saved text with a name can hold blanks in capitals and square brackets: `Hi [NAME], your order [ORDER NUMBER] left today.` Picking it opens one form with all blanks and the finished text. Enter goes to the next empty blank and copies after the last one, an empty blank keeps its brackets, the arrow down takes a recent copy. Write other kinds of gaps (`___`, `{name}`) this way when you import.

Blanks whose name contains ORDER, NUMBER, LINK, MAIL and so on are filled in ahead with a copy from the last half hour that fits, with its age beside it. In other languages, add your words to the three lists in `Words.swift` and keep the English ones. After the first use a number blank takes only numbers of the same shape. A value that already went into a text is offered, not filled in, because it is probably the last customer's. The same holds for copies from before the app started, and for a copy that fits two blanks. Tell the user to look at the number before they send.

## Where a text came from
The `detailed` layout shows the page address, the app and the first copy date, with the buttons "Copy with source" and "Write source". In the other layouts they are in the right click menu, or Cmd+S and Cmd+L. Copying the same text again never changes the first date or the source. Safari, Chrome, Edge and other Chromium browsers put the page address on the clipboard. Firefox, mail and documents do not: say so, and show "Write source".

## What is in a backup
Time Machine gets `saved-texts.json` (names, texts, written sources) and `settings.json`. After a restore the app reads both. Recent copies, pictures, page addresses and dates are left out on purpose, so deleted copies do not live on. Older backups keep older versions of the saved texts.

## Starting points for typical days

Use one as a draft, then change it with the user's answers.

- **Loses recent things, writes a lot:** the defaults.
- **Same replies all day:** `"layout": "saved"`, `"cleanShortCopies": true`, plus their texts through `./build.sh import file.json`. Many texts with similar wording need clear names, search looks at names too. The first nine get Cmd+1 to Cmd+9, so put the most used ones first in the file.
- **Research and writing:** `"layout": "detailed"`, `"keepDays": 0`. Say that the page address is a help, not a full reference: title, date and page number go into "Write source".
- **Unsure with computers, or reads better in large print:** `"dockIcon": true`, `"textSize": 18`, `"layout": "detailed"`, `"startAtLogin": true`.
- **Code and terminal:** `"monospace": true`. Text is always stored exactly, with indentation and trailing spaces. Leave the secret filter on, developers copy keys more than anyone.
- **Design:** `"save": ["text","images","files"]`, `"layout": "detailed"`. Agree on `keepImageDays` and `maxImagesTotalMB` with the free disk space in view.
- **Other people's data (clients, patients, money):** `"keepDays": 1`, their work apps in `skipApps`. If the rules at work are unclear, set `"startPaused": true` and ask them to resume only after they have asked.

More than about six saved texts: suggest the `saved` layout. In the other two they push the recent entries out of view.
