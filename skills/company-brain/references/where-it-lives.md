# Where the folder lives

Read the part that fits the user. AI tools load the start page reliably only when they are opened in this folder, so say that in plain words.

## One person, one computer

`company-brain` (in German `firmenwissen`) in the folder they opened you in, if that is their own work folder. Otherwise in Documents or in the synced folder they already use, where they find it again without you. If that one belongs to another company, add the name. Sync alone is not a backup: a deletion syncs too, and older versions are kept only for a while. Without sync, tell the user that there is no backup yet.

## A team without GitHub

Use the shared folder the team already has (Google Drive, Dropbox, OneDrive, SharePoint, a server). Move only the finished folder there, never the raw material it was built from.

- AI tools on a computer read local files, so whoever uses one needs the desktop sync. Mark the folder as "available offline".
- Keep the files as `.md` text. On the computer a Google Doc is only a link, and an AI cannot read it.
- Everyone with access can read everything. If only some may see a topic, it gets a second folder with its own access. A note saying "confidential" protects nothing.
- One named person who agreed to it keeps the pages. Tell the user to ask them first, and say in one sentence what the job is. The best moment is a meeting that happens anyway: whoever writes the notes updates the page.
- Two people in one file at the same time can create a "conflicted copy". The weekly check finds it.

## People who read on a phone or on paper

Most phones and many computers do not open `.md` files in a readable way. So everybody who is not a developer gets a reading copy, also for a single page:

```
python3 <skill folder>/scripts/make_copy.py <company folder>
```

It makes one HTML file inside the folder with every page for people, each on its own sheet, and a PDF if a browser is installed. So the copy of a folder with its own access stays behind that access. The PDF goes to phones and to the printer. Look at it before you hand it over. If they asked for a number of sheets, count: the script says how many printed sides it made. Without Python, build a PDF or Word file with all pages people need. A copy that sends the reader to a page that is not in it is broken.

After a change, make a new copy and say that it replaces the old one, also the one on the wall.

## Bring in a colleague

Send them COMPANY.md first, not the folder. Let them ask the AI one real question from last week. What it cannot answer is the next line on the page.

## A team that uses git

Put the folder in its own private repository. A deleted login stays in the history, so change the login itself. Do not create, publish or push a repository without a yes.

## A folder or wiki already exists

Read it first and ask what people really open. An old wiki that nobody reads is material, not a model. Do not rebuild it.

Keep existing rules and names. The names in the table in SKILL.md are fixed, because the check uses them. If a file already does one of these jobs under another name, propose to rename it. Show the list of planned changes before you write. If AGENTS.md or CLAUDE.md exists, add the missing parts and keep every rule. If two rules disagree, ask.

If the wiki or a task tool is alive, do not copy it. Link to it in the table "Where the rest is".

## Which start page

| Tool | What it needs |
|---|---|
| Codex and most other coding agents | AGENTS.md. For a single page, two sentences that lead to it, see the example |
| Claude Code | CLAUDE.md with the single line `@AGENTS.md`, or `@COMPANY.md` for a single page, without backticks |
| Claude or ChatGPT app | a project with the text as project knowledge, see below |

If they open an AI in the folder, create both. Without CLAUDE.md, one in a folder above could be read instead.

## Only a chat app, no folder

Do the same interview in the chat. The result is one document, because some plans allow only a few files per project.

1. For one person that is the single page as it is. For a team, write one document called `company-brain.md`. Start it with `<!-- company-brain v1 -->` and the sentence "Each heading named like a file is that file." Then the text of every file under its own heading, COMPANY.md first, AGENTS.md last. Leave out CLAUDE.md.
2. Give it as a download if the app can create files, otherwise as one block to copy.
3. Say how to use it: create a project in the app, add the document, and copy the rules for the AI into the project instructions. Without projects, attach it at the start of a new chat.
4. Go through the check by hand, unless the app can run scripts. The script expects separate files.
5. For the test, the user pastes the document and the new case into a temporary chat. Chats inside a project may remember this conversation, so their answers prove less.
6. The app usually cannot change the document. After a session that changed something, hand over the complete new version and say that it replaces the old one.
