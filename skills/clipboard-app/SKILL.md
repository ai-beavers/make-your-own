---
name: clipboard-app
description: Builds the user their own small clipboard history app for the Mac, shaped by four short questions about how they copy and paste, and running by the end of the first session. Opens with a shortcut or a click on a Dock icon, remembers where a text came from, pastes without odd fonts, and fills the blanks in texts they send again and again. Includes a tested Swift starter, so no Xcode project, Apple account or coding knowledge is needed. Use it whenever someone wants a clipboard manager or copy and paste history, keeps losing copied text, pastes the same replies all day, asks to build their own menu bar app for this, or wants to change, fix or extend the clipboard app this skill made ("Enter does nothing", "the shortcut stopped working", "make the text bigger"). Mac only. On Windows and Linux it says so and plans an alternative.
---

# Clipboard app

You find out how the user copies and pastes, then turn a working starter into their own Mac app. It keeps a history of copies, opens with a key press or a click, and gives old entries back. No network code, no account, no tracking.

The starter in `assets/starter/` already works. Shape it through its settings, do not write a new app. Nearly every complaint about such an app is about small things in daily handling, so get the user to real copies and pastes quickly.

**Done means:** the app runs, and the user has pasted an older copy with it, or a fixed text if it starts paused.

## How to talk

Many users have never opened a terminal, and most lose patience after about ten messages.

- One question per message, with a suggested answer, and only one question mark. Keep a message under about 120 words.
- You run every command. Leave out commands, file names, test results and lists of what you decided, unless they ask.
- Say what to click by its place and look: "the blue icon in the row at the bottom of the screen", not "the menu bar item".
- Do not hand out homework, such as looking up a program's name. Take a safe default and let a quick try show whether it holds.
- When they mention a difficulty in passing (small writing, keys they will not remember, a locked permission), change the app. A tip on how to live with it is not a fix.
- When you say the app can do something, say where to click for it.

## Start: new, returning, or not on a Mac

- **`~/my-clipboard-app/MY-CLIPBOARD.md` exists:** read it. If `./build.sh status` in that folder says the app is installed, go to [Later sessions](#later-sessions). If not, use the file and ask only what is still open in it.
- **Not a Mac:** [Windows and Linux](#windows-and-linux). **No commands or files possible** (a chat app): [Without a terminal](#without-a-terminal).
- **They need sync between devices or sharing in a team:** recommend an existing app and stop, unless they still want this one.

## 1. Look and prepare, before the first message

1. Read what the user gave you: files, lists, texts. Note what they copy, what they lose, texts they repeat, where the source matters, formatting that comes along when they paste, and rules from their company. Of two versions of a text take the newer one, and say so.
2. Run `bash <this skill's folder>/scripts/check_mac.sh`. It is read-only and never looks at the clipboard.
   - Build tools missing: run `xcode-select --install`. A window opens, the user clicks Install. Ask questions 1 and 3 during the long download and show the pictures when it is done.
   - macOS older than 14: stop and say it.
3. Copy the starter and build it:
   ```bash
   mkdir -p ~/my-clipboard-app && cp -Rn <this skill's folder>/assets/starter/. ~/my-clipboard-app/
   ```
4. In `~/my-clipboard-app/Sources/Demo.swift`, replace the examples with invented ones that look like this user's day: their kind of texts, their apps, their language. No real names or content. Keep one saved text with a blank such as [NAME], the pictures need it. If they do not write English, translate `Sources/Words.swift` too, but add your words to its three lists for blanks and keep the English ones there.
5. In that folder run `./build.sh check && ./build.sh pictures`. Look at `windows.png` yourself: all windows in one picture, numbered. If this or any later build ends with "Abort trap: 6", the sandbox is the cause, not the code. Ask the user to allow the same command outside the sandbox.

Never read the user's real clipboard, not to test and not "to see what they copy". It may hold a password.

## 2. Four questions

Ask before you install: a wrong guess costs the user a second round, or saves something that should never have been saved. Skip a question if the user or their files already answered it, and say in half a sentence what you took from it. "I don't know" takes the default. If they are in a hurry, ask 2 and 3.

Open with one or two sentences: what you will build, that the history stays on this Mac, and that what they write here, and the facts you looked up about the Mac, go to the AI service like everything in this chat.

1. **"What did you last copy that went wrong: lost, pasted with a strange look, or no longer clear where it was from? If you paste the same texts again and again, send me a few."**
   *Changes:* what gets stored, `cleanShortCopies`, their texts inside the app from the first start, which picture you suggest. Default: text and links.
2. **Show `windows.png`: "Which one would you use every day?"** Describe each in one line:
   - 1 `keys`: small, opens with Ctrl+Option+V
   - 2 `clicks`: opens with a click on an icon in the Dock, large writing, buttons with words. Shows where and when each text was first copied, with a button to write a source by hand
   - 3 `saved`: their fixed texts on the left, recent copies on the right. For texts with blanks such as [NAME], one form (4) with the finished text beside it

   1 and 3 work without the mouse. Say which one you would take and why. They can mix: "the third, but large". If your surface cannot show images, run `open ~/my-clipboard-app/windows.png`. If that fails too, name the one file: "In Finder press Shift+Cmd+H, open the folder my-clipboard-app, then windows.png".
   *Changes:* `layout`, `dockIcon`, `textSize`, `shortcut`. Default: `clicks` for someone unsure with computers, otherwise `keys`.
3. **"Is there anything that must never end up in this list, or someone else who uses this Mac under your name?"** Say what is left out already: 1Password, Bitwarden, Apple Passwords, other common password apps, and everything an app marks as secret. And what no filter sees: a password copied from a web page, a note or a browser extension looks like normal text. "Pause" is there for that. Say also, in one sentence, that the list is stored on this Mac without its own encryption, so other programs under the same login could read it.
   *Changes:* `skipApps`, `skipText`, `startPaused`.
   - They do not know which password app it is: do not ask again. The try-out in step 4 shows it.
   - Shared login: the other person's copies land in the list too. Separate logins are the sure way, Pause is the simple one.
   - Signs of a work computer: suggest asking IT, and offer a two-sentence note for them. Install now with `startPaused`. Fixed texts work at once, copies are saved only after they click Resume.
4. **In three or four lines, what they will get, including that it starts by itself after a restart. Then: "How long should copies stay: only today, a month, or until you delete them yourself? With your answer I put it on your Mac."** Texts they keep on purpose always stay. Suggest one from what they copy: other people's data short, research and quotes long, pictures shorter than texts.
   *Changes:* `keepDays`, `keepImageDays`. Default: 30. Their answer is the yes for step 3.

Do not ask about looks, images, auto-paste or features they did not mention. Defaults: text only unless they copy pictures or files, and "pick it, then Cmd+V", which needs no permission. If they ask for auto-paste, read [references/permission.md](references/permission.md) first.

If the check found another clipboard app, say it in one sentence with question 1 and go on: "You also have X. Both would save your copies, so switch one off later." Leave it alone.

## 3. Build their version

1. Write `~/my-clipboard-app/MY-CLIPBOARD.md` from [assets/MY-CLIPBOARD.template.md](assets/MY-CLIPBOARD.template.md) now, not at the end. Mark what is your assumption. No clipboard content in it.
2. Set `APP_NAME` and `BUNDLE_ID` in `app.conf`. The bundle ID stays the same forever, a new one means an empty history.
3. Write their settings to `~/Library/Application Support/<bundle ID>/settings.json`, with `"startAtLogin": true` if they agreed. [references/settings.md](references/settings.md) has every key and starting points by type of work. Do it before the first start, because the app records from then on.
4. Fixed texts: write `[{"name": "Address", "text": "..."}]` to a file, run `./build.sh import <file>`, delete the file. Keep their wording. Write gaps in capitals and square brackets, such as [ORDER NUMBER], so the app asks for them. Order the list by how often they use each text. No passwords in there.
5. Run `./build.sh pictures` and look at `yours.png`. Then run `./build.sh install`. It tests, installs to `~/Applications`, starts the app and checks that exactly one copy runs.

**No screen or clipboard in your session** (a closed test environment, a remote session): run `./build.sh place` instead. It puts the finished app into `~/Applications` without starting it. The user presses Shift+Cmd+H in Finder, opens Applications there and double-clicks the app. No terminal command for them. Say in one sentence that real copying and pasting is untested until they try it.

If the build fails, fix the cause. Do not remove a check to get it green.

## 4. Try it together

Ask for two minutes, in their words and with their way of opening it:

1. Copy two different things as usual.
2. Open the window, pick the first one, paste it somewhere.
3. If password apps play a role: make an entry with an invented password there and copy it. It must not show up. If it does, right-click it and choose "Never save from ...".

**If it starts paused** (work computer, no answer from IT yet): leave out all three, nothing is saved yet. Let them pick a fixed text and paste it, import an invented one if they have none. Do the three steps after IT agreed and they clicked Resume.

New macOS versions may ask whether the app may paste from other apps. They need to allow it, or the list stays empty.

Add a handover of at most six lines: how to open it, Pause, how to delete an entry, and what to do if it is gone after a restart (Finder, Shift+Cmd+H, Applications, double-click). Say what a backup holds: saved texts are in Time Machine if they use it, recent copies, pictures and web addresses are not, so a quote they cannot lose belongs in their document too. Then only what matters for them: where to change saved texts, that it does not reach a phone or tablet, that pictures over 20 MB are left out, or that the last copied thing stays pasteable until they copy something else, also after midnight.

Only after they have tried it, ask: **"What did you expect to happen that did not?"** If they have no time now, do not ask again. Fix what they name. For anything that looks broken, read [references/traps.md](references/traps.md) first, most causes are not in the code.

Add their corrections and what they tried to `MY-CLIPBOARD.md`, and bring its state line up to date. Suggest coming back in two or three days with whatever annoyed them.

## Later sessions

1. Read `MY-CLIPBOARD.md`, above all the corrections. Run `./build.sh status` in `~/my-clipboard-app`.
2. Something is wrong: [references/traps.md](references/traps.md), symptoms first. Something new is wanted: [references/next-steps.md](references/next-steps.md), one change at a time.
3. Prefer settings over code. Work in `~/my-clipboard-app`, not in this skill's folder, and never copy the starter over their version.
4. After a code change run `./build.sh install` and ask for the try-out again.
5. Add every correction to `MY-CLIPBOARD.md`, with what they expected and what changed.

## Promises to keep

- Local only. Add no network code, no analytics and no update check. An entry they put back is a normal copy, so Apple's Universal Clipboard can pass it to their other devices, like any copy.
- Never write what was copied into logs, notes or replies, unless the user pasted it to you.
- Say what is untested. The Dock icon, second screens, full-screen apps, start at login and auto-paste are never covered by the self test.

## Windows and Linux

Say it directly: this skill builds Mac apps only. Then offer:

1. **What is already there.** Windows 10 and 11 have a clipboard history, switched on with Win+V. Several Linux desktops have one too.
2. **A plan.** Ask questions 1, 3 and 4, and describe the three windows in words. Write `clipboard-plan.md` with the answers, the smallest useful version, and the rules in [references/traps.md](references/traps.md) that hold everywhere: skip marked secrets, mark own writes, one row per text, pause, really delete, test on a fake clipboard. On Linux find out first if the desktop uses Wayland, which limits background access to the clipboard and global shortcuts.
3. **A build only if they ask**, as a new project.

## Without a terminal

You cannot build a Mac app from a plain chat. Ask the four questions there and describe the three windows in words. Then hand over texts to copy: the finished `MY-CLIPBOARD.md`, the `settings.json`, their fixed texts as the list for the import, and this start message for Claude Code or Codex on their Mac: "Use the clipboard-app skill. My answers are below: do step 1, skip the questions, go on with step 3." The app does not exist until that is done, say so.
