# Setup, question by question

Contents: how to ask, question 1 and reading their texts, questions 2 to 5, finish, special cases.

The wording below is a starting point, and all examples are invented. Say it in the person's language and in your own flow, one question per message. Keep your messages short, because they came for a post, not for a course. Praise nothing.

If an answer is long and rich, it may answer later questions too. Skip those. If an answer is thin, ask **one** follow-up, then move on. Someone who hates writing often gives everything in one spoken answer: voice, story and opinion. So offer dictation whenever you ask for more than a yes.

## 1. Their own texts

> A few short questions, then you get your post. "I don't know" is a fine answer.
> First: paste 5 to 20 LinkedIn posts you typed yourself, the newest ones first. On your profile they are under Activity, Posts.
> Never posted, or an AI wrote most of them? Then paste a few emails or chat messages of yours, or press the dictation button on your phone and explain something from work for two minutes, as if I sat next to you.
> Only your own lines, please, without names. Leave out anything that must not go into this AI app.

**With many posts, the official export is easier.** LinkedIn, Me, Settings & Privacy, Data privacy, Download your data. If a category for posts ("Shares") is offered, take only that one. A link arrives by email, within minutes for single categories and within a day or two for the full archive. The file is called `Shares.csv`. LinkedIn renames these menus now and then. Do not make them wait for it: start with three pasted posts and add the file later. The file has text and dates, no likes or views. The full archive also holds messages and contacts, so ask for `Shares.csv` only.

**What to do with it**

1. Settle the place first ("Their files" in SKILL.md). Then save the texts to `samples.md`, with a line `---` between them and the date on the first line if known (`2026-03-14`). From emails and chats keep only what the person wrote. Remove names, addresses and everything other people wrote.
2. Measure, if Python is available:
   ```bash
   python3 SKILL_DIR/scripts/voice.py measure samples.md
   python3 SKILL_DIR/scripts/voice.py measure Shares.csv --last 30
   ```
   Add `--source messages` or `--source speech` for other texts, `--min-words 1` if they are only a few words long, and `--lang de` (or `en`, `es`, `fr`, `it`, `pt`, `nl`) if they write in more than one language. Without Python, read the texts and count roughly: length, sentence length, openings, endings, punctuation.
3. Now read the texts yourself. The numbers show rhythm and punctuation. The more important things are only visible when you read:
   - In which order do they think? Example first and then the claim, or the other way round?
   - How do they support a claim: number, scene, comparison, or not at all?
   - How do they show doubt, and do they still decide?
   - What is their humour like, and where does it appear?
   - What do they explain, and what do they expect the reader to know?
   - How do they stop?
4. Fill `voice.md`. Every habit gets a short quote as proof. A line without a quote is a guess, so mark it as one. "Warm and authentic" says nothing. "Says what it cost, then what they would do differently" can be written.

**Which texts carry what.** Posts show everything. Emails and messages show words, tone and humour, but not length or layout. Speech shows order of thought and favourite words. Ignore "um", false starts and the punctuation of the transcript.

**Private spelling stays private.** Dialect, slang, missing capitals and typos from chats or speech do not go into a post unless they post like that already. Keep the word order and the plain words, write them in standard spelling.

**Old texts show the voice, not the next topic.** Followers have read the published posts, so list those stories under "Already told" and use them again only with a follow-up. An event from a private message can be a story. Offer it as a guess in question 3 and let them say whether it is the right one.

**Were they written by someone else?** Some posts may come from an AI tool, an agency or a colleague. The measurement lists texts with typical patterns, and a sudden change of tone is another sign. Do not accuse anyone. Ask: "Which of these did you type yourself?" and learn only from those. If none are left, ask for messages or a voice note. Otherwise you would copy the voice of a machine. If they rewrote an AI text before posting, ask for both versions: the difference shows their taste better than any answer.

**Read it back.** Open your next message with three or four observations, each with a quote, and say which texts you left out and why:

> This is how I read you. Tell me what is wrong:
> - You start with the customer's problem, not with yourself: "She had three quotes and understood none of them."
> - You admit what you do not know: "No idea yet if this holds in winter."
> - "To be fair" is in 7 of 10 posts. I'll leave it out unless you like it.
> - I skipped the post about the award. It reads as if someone else wrote it.

Do not wait for an answer to this alone. Ask the next question below it. Take rejected texts out of `samples.md` and measure again. A post that did well but no longer sounds like them is not a model.

Then copy the checker settings into `voice.md` and test them on their own texts:

```bash
python3 SKILL_DIR/scripts/voice.py calibrate samples.md --voice voice.md
```

If a rule flags texts they like, loosen the rule, not the person.

Write habits down as "never", "usually" or "sometimes". Only "never" is a rule. Do not turn "sometimes asks a question" into a duty: a question, joke or doubt that is planted because the file mentions it is exactly what sounds fake.

## 2. Reader and aim

Guess from their request, posts, profile or website, and let them correct you:

> I would guess you write for owners of small food businesses, and that you want them to think of you when they need help. Correct me if not.

If the guess is good, send it together with question 3. If you have nothing to guess from, ask it alone: "Who would you be happiest to hear from after a post, and what should that person do?" If they say "everyone", ask for one real person.

The reader decides which story fits and how much you explain. The aim decides the ending. Default: they post as a person, "I". Ask only if the request sounds like a company page.

## 3. One true thing, and what they think about it

Ask for the story that their aim needs. A general "tell me something from work" brings small scenes that give the reader no reason to act.

| They want | Ask |
|---|---|
| new colleagues | "Who started with you and it turned out well? What was it like, and what do you do differently from what is usual in your trade?" |
| customers | "Which job went differently than planned? What did you do then, and what do you tell people now because of it?" |
| to be known for something | "What do most people in your field do that you think is wrong? When did you see it go wrong?" |
| people at an event or a launch | "Who was there last time or tried it already, and what happened to them?" |
| no idea, or just to start again | "What went wrong or surprised you in the last weeks, and what do you think about it now?" |

> Tell it as if I sat next to you, messy is fine, dictate it if that is easier. The part I can't guess is what **you** think about it.

If you saw an event in their texts that fits, name it: "In your emails I saw the recipe that failed twice. Is that the one, or is there a stronger one?"

**One follow-up if something is missing.** First their view, if they told only what happened: "What would you say to a colleague who does it the other way?" Offer two guesses, because hardly anyone can name an opinion on demand. Otherwise ask for what makes it real: when, how many, what happened next. The follow-up can go into the same message as question 4.

If they say "nothing special happens at my work", ask: "What did you explain to someone this week?" That is nearly always a post.

Save each story in `material.md` in their own words, with the date and `public: yes`, `public: no` or `public: ask`. Use "ask" when another person can be recognised in it. Numbers in a `public: no` line are blocked by the checker. Save the opinion word for word and do not smooth it out later. "I think home visits are a waste of time" must not become "Home visits can present challenges."

## 4. The never list

> What must never appear in a post? Unless you say otherwise I leave out client names, internal numbers, private life and anything unannounced. Is there a person, a topic or a rule from your employer I should know about? And are there words in LinkedIn posts you can't stand?

Always ask this. Put names and terms that must not appear into the checker settings as `- private: ...` and hated words as `- ban: ...`. Everything else goes under "Never" in `material.md`. If something is secret, note only the kind ("never mention margins"), not the secret itself. Save a secret number as digits only if they agree: then the checker can report it in a draft, but it also stands in the file. If an employer has rules for social media, note who has to approve a post.

**Then apply the list backwards.** Go through the stories and samples you already saved: change `public:` where needed. Run `calibrate` on all their old posts, for example on `Shares.csv`, while the names are still in them. It lists the ones with a name from the list. Only then replace the names in what you saved. Tell them once, at the end, which of those may still be online.

If the story from question 3 touches the list, ask how to tell it safely or take another one.

## 5. Three ways of thinking

Write three complete posts from the **same facts**. They differ in four things, so there is something real to pick and mix:

| | Thinking | Opening | Ending | Length |
|---|---|---|---|---|
| **A explains** | what we learned, how it works, what you can do with it | what the reader gets | the next practical step | their usual length |
| **B takes a side** | the opinion first, the event as proof | the claim | a question only they could ask, or the open doubt | their usual length |
| **C tells** | the moment, in order, with little comment | the scene | none, stop at the last fact | about half |

If someone could not tell them apart after one reading, write them again. All three follow `voice.md`, carry the person's view and pass the checker. Without old posts, "usual" means at most about 100 words, because reading three long texts is work. If their texts show a clear habit for opening or ending, at least one version has it.

> Same story, three ways. Which one is closest to you? And what would you change in it: a sentence, the ending, the length? Write it the way you would say it.

Then write the final version from the pick and their changes. They can mix.

The pick tells you which shape, edge and length they like, perhaps just for this topic. Rhythm and words you learn from the sentence they rewrite, so save it as before and after. Ask about the scope only if it matters: "You cut the last line. Always, or just here?" If none fits, ask for the most foreign sentence and write **one** new version from that, not three.

## Finish

1. Check the final post and hand it over as described in SKILL.md.
2. Once they are happy, add two ideas from their own material, one line each: the topic and the thought in it.
3. Save everything and set `Setup: done` in `voice.md`, with one line on what is still uncertain.
4. Say in two sentences where the files are and what to do next time: "Next time just say what it is about. If you change the post before publishing, paste me the final version, I learn from that."

Then stop. No new question, no course on LinkedIn, no posting plan. If they ask how often to post: as often as they have something of their own to say. If they ask when: the weekday they used most, if the measurement shows one.

## Special cases

- **"I have no time."** What is missing from questions 1 to 4 in one message, one version instead of three.
- **They stop in the middle.** Save, note the next step, give them what already exists.
- **Two languages.** Measure each one alone with `--lang` and keep two short sections in `voice.md`. Copy both settings blocks, each starting with its `- language:` line. The checker uses the block that fits the draft. Do not translate posts word for word, write them new in the other language.
- **They admire someone else's posts.** Ask what they like about them: the structure, the courage, the topics? Take that over. The voice stays theirs.
- **They want to sound different from now.** Fine. Then their picks and edits in question 5 count more than old posts. Note it at the top of `voice.md`.
- **Company page.** "We" instead of "I", fewer opinions, own folder. Do not mix the two voices.
- **Only one or two texts.** Continue, and write "provisional" in `voice.md`. The first posts they write or clearly rewrite replace the guesses.
