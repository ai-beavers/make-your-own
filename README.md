# make your own

I'm Vlady, and in 2026 I built eight things with AI. This page helps you make your own version of each one.

Six of them are **skills**. A skill is a set of instructions your AI follows. It looks at what you already have, asks a few short questions, and gives you a real result in the first session. Then it remembers what it learned about you, so the next time is faster. The other two are finished Mac apps.

You need an account with an AI service such as Claude or ChatGPT. **Not sure where to start? Take linkedin-writer.**

## Start

**In the Claude or ChatGPT app**

1. Download the zip from the table below.
2. Claude: open Customize, then Skills, and upload the zip. Some accounts show Plugins instead. If you see neither, switch on code execution in the settings. ChatGPT: open Skills, then Add, then Upload, if your plan has it.
3. Start a new chat and write: "Set me up with linkedin-writer."

No upload button? Unzip the file, attach SKILL.md and the files in its folders to a new chat, and write: "Follow SKILL.md and set me up."

**In Claude Code or Codex**

Paste this:

```
Install the skill "linkedin-writer" from https://github.com/ai-beavers/make-your-own for me, then start it and set me up.
```

Swap the name for any skill below.

## The six skills

| Skill | What you get | What you need | Download |
|---|---|---|---|
| [linkedin-writer](skills/linkedin-writer/SKILL.md) | a LinkedIn post that sounds like you, and a writer that remembers how you talk | a few texts you wrote, or two minutes of talking | [zip](https://github.com/ai-beavers/make-your-own/releases/latest/download/linkedin-writer.zip) |
| [company-brain](skills/company-brain/SKILL.md) | one page, or a small folder for a team, that tells your AI and your colleagues how your company works | your website, notes or a price list | [zip](https://github.com/ai-beavers/make-your-own/releases/latest/download/company-brain.zip) |
| [ai-level-test](skills/ai-level-test/SKILL.md) | a score of how you use AI, with quotes from your own answers, and a four week plan for your job | about ten minutes | [zip](https://github.com/ai-beavers/make-your-own/releases/latest/download/ai-level-test.zip) |
| [training-coach](skills/training-coach/SKILL.md) | an answer whenever you ask: train or rest today, and exactly what | nothing. A training log or an Apple Health export helps | [zip](https://github.com/ai-beavers/make-your-own/releases/latest/download/training-coach.zip) |
| [my-newspaper](skills/my-newspaper/SKILL.md) | one page about your own topics, ready to print, with a list of sources | an AI with web search, and a printer | [zip](https://github.com/ai-beavers/make-your-own/releases/latest/download/my-newspaper.zip) |
| [clipboard-app](skills/clipboard-app/SKILL.md) | your own small Mac app that remembers what you copy | a Mac with macOS 14 or newer, a free download from Apple, and Claude Code or Codex | not for the chat apps |

## The two finished apps

For Macs with an Apple chip (M1 or newer). Paste the text into Claude Code or Codex.

**[Klangdeck](https://github.com/Gw3i/klangdeck)**, a 3D soundboard with 16 big keys for your own sounds:

```
Get https://github.com/Gw3i/klangdeck and read its README. If Node.js 24 or newer is missing, help me install it. Then run npm ci and npm run package, move Klangdeck.app to my Applications folder, open it, and show me how to add my first sound.
```

**[AI Wrapped](https://github.com/ai-beavers/ai-wrapped)**, your year with coding agents such as Claude Code and Codex, counted on your own computer. It cannot see chats from the Claude or ChatGPT app:

```
Get https://github.com/ai-beavers/ai-wrapped and read its README. If Node.js 24 is missing, help me install it. Then run npm ci and npm start, and show me where to click for my own recap.
```

## Good to know

- **Where your answers go.** Most skills save what they learn as plain text files in a folder of yours. In a chat app they hand you the text to keep. Whatever your AI reads is processed by the company behind that AI, as in any chat. Leave out passwords and other people's private data.
- **clipboard-app** keeps a history of what you copy on your Mac. It skips password managers and things that look like secrets, but no filter sees everything, and the history is not encrypted by the app. Use its pause button.
- **training-coach** is for healthy adults. It is not medical advice and no doctor has reviewed it. Chest pain, fainting or breathlessness: call for medical help, do not ask an AI.
- **ai-level-test** is for you, not for hiring decisions.
- AI makes mistakes. Read what it wrote before you publish, print or rely on it.
- All people, companies and numbers in the examples are invented.
- Something is wrong or missing? [Open an issue](https://github.com/ai-beavers/make-your-own/issues).

## How these were tested

On 31 December 2026, 18 invented people, each played by an AI, used the skills in real Claude sessions: a heating engineer who never posted, a tram driver with bees, a designer, a new father who lifts, and others. Each of them also got a plain one-line prompt for the same job.

| | With the skill | With the one-line prompt |
|---|---|---|
| Better result, judged by an AI that did not know which was which | 17 of 18 | 1 of 18 |
| Checks passed, 10 per person | 162 of 180 | 109 of 180 |

What this does not prove: no real person has tested them yet, and we improved the skills between three rounds with the same people. In the first try with six people the skills had never seen, they won 4 of 6. The one loss at the end was clipboard-app, against an app written from scratch.

The six skills are under the [MIT license](LICENSE). Klangdeck and AI Wrapped have their own pages and terms. Made by [AI BEAVERS](https://ai-beavers.com).
