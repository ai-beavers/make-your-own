# Filled examples

Read the one that fits before you write: "One page" for a person who works alone, "A small set" for a team. They show the length, the tone and how sources and gaps look. Companies, people and numbers are invented. Copy the form, never the content.

## One page

The case: a proofreader who works alone gets the same enquiry several times a week. Today is 2030-03-05.

```markdown
<!-- company-brain v1, one page -->
# Fennimore Quill, proofreader

I correct texts for small publishers and clubs, by mail, all over the country. I work alone.
Source: Fennimore, 2030-03-05. A line from somewhere else says so.
Last checked: 2030-03-05 by Fennimore

## What I get asked most

- **What does it cost?** 6 euros per page, tax included. A page is 1,500 characters.
- **How fast are you?** Up to 40 pages in five working days, counted from the day the whole text is here.
- **Do you also improve the style?** I mark what sounds odd. I do not rewrite.

## What I do

- Spelling, grammar and one second look after your changes.
- Not included: layout and checking of facts.
- I do not do: translations and theses.

## How I answer

1. Say if I take this kind of text.
2. Name the price for their number of pages, then the time.
3. Ask for the text as a Word file.

In my own words:

> Hello Mr Example, club magazines are fine. 24 pages cost 144 euros and take five working days from the day I have everything. Just send me the Word file. Best, Fennimore

Check before it goes out:

- "From the day I have everything" is in it. In 2029 a club sent half the text and still expected the first date.

## Coming up

- Away: 2030-04-08 to 2030-04-26. Say that new texts start on 2030-04-29

## Decided, and why

- No work overnight, not even for more money. Why: I miss mistakes when I am tired

## Old, do not use

- Website: "also translations". True is: not since 2027

## Not settled yet

- Is there a discount for regular customers? Until then: do not offer one

## For the AI

(the lines from the template)
```

The note that goes next to it when they open an AI in the folder, AGENTS.md: "This folder is the memory of Fennimore Quill, proofreader. Read COMPANY.md before you answer. All rules stand at its end." And CLAUDE.md: `@COMPANY.md`.

# A small set

The case: a two-person firm mixes vegetable seeds and sells them to garden shops. The user gave a catalog from two years ago and a stock list. The job they do again and again: answering shops that ask about delivery and returns. Today is 2030-03-05.

## COMPANY.md

```markdown
# Rill and Radish: start here

We mix vegetable seeds for small gardens and sell them to garden shops in the region.
Source: Wilda, 2030-03-05. A line from somewhere else says so in brackets.
Kept by: Wilda. Last checked: 2030-03-05 by Wilda

## What we get asked most

- **When does my order arrive?** Ten working days after we confirm it. In March and April fifteen.
- **Can I send back what I did not sell?** Yes, unopened boxes until the end of September. The shop pays the postage.

## What we do

- Seed packets for vegetables and herbs, sold by the box.
- Not included: the display stand. Shops often think it comes with the first order.
- We do not do: orders from private gardeners. We send them to the nearest shop.

## Prices and numbers

| What | Value | How we know | Say it outside? |
|---|---|---|---|
| Box of 50 packets | 85 euros plus VAT | confirmed: Wilda, 2030-03-05 | yes |
| Display stand | 40 euros plus VAT | confirmed: Wilda, 2030-03-05 | yes |
| Varieties in stock | 64 | confirmed: stock list, 2030-02-26 | yes |
| Varieties by next spring | 80 | target: Wilda, 2030-03-05 | no |
| Share of seeds that sprout | open | open | no |

## Who to ask

- Orders, prices, returns: Wilda
- Seeds, mixing, stock: Osric

## Old, do not use

| Where it still stands | What it says | What is true |
|---|---|---|
| Catalog 2028, page 2 | "over 200 varieties" | 64, see above |
| Catalog 2028, page 9 | Gift sets with a clay pot | Stopped in autumn 2029, too many broke in the post |

## Not settled yet

- Do we still deliver by bicycle inside the town? Only the catalog of 2028 says so. Ask Wilda. Until then: do not offer it
- What do we charge for a second display stand? Ask Wilda. Until then: say that she will answer

## Where the rest is

| You want to | Open |
|---|---|
| answer a shop | recipes/answer-a-shop.md |
| see what is coming up and who does it | STATUS.md |
| know what was decided and why | DECISIONS.md |
```

Why it works: a new helper reads it in two minutes and can answer the two questions that come every day. "64" and "over 200" stand on one page, and it is clear which one counts. What nobody confirmed is not told to a customer.

## recipes/answer-a-shop.md

```markdown
# Recipe: answer a shop

Use when: "answer this shop", "a shop asks about delivery"
Needs: the message. If the order number is missing, ask the shop for it first.

1. Answer the question in the first sentence.
2. Add one sentence about what happens next and who does it.
3. For a first order, say that the display stand costs extra.

Tone: "Hello" and the first name. Short. No exclamation marks. End with "Greetings from the seed room".

Example, sent by Wilda:

> Hello Thorvi,
> your box leaves us on Tuesday and is with you by Thursday. I will send the parcel number as soon as I have it.
> Greetings from the seed room, Wilda

Check before it goes out:
- No delivery date in March or April without asking Osric. In spring 2029 we promised ten days and needed three weeks.
- Display stand mentioned? A shop once refused to pay for it, because our offer did not say it was extra.

Ask first: Wilda reads every answer before it is sent.
```

## STATUS.md

```markdown
# What is coming up

Last checked: 2030-03-05 by Wilda

## Dates

- Closed: 2030-04-02 to 2030-04-06. Orders after 2030-03-26 leave us on 2030-04-09

## To do

- Take the gift sets out of the catalog | Wilda | 2030-03-15
- Test how many seeds sprout, shops keep asking | Osric | open
```

## DECISIONS.md

```markdown
# Decisions

## 2030-03-05: The display stand is named in every offer

Decision: Every offer says that the display stand costs extra.
Why: A shop refused to pay for it, because our offer did not mention it.
Source: Wilda, 2030-03-05

## OPEN (autumn 2029): No more gift sets

Decision: We stop selling gift sets.
Why: Too many clay pots broke in the post.
Source: Wilda, 2030-03-05, from memory
```

## The test at the end

New case: "Hi, this is my first order. What does a box cost, and can I have it by the end of next week?"

> Hello Jorun,
> a box of 50 packets is 85 euros plus VAT. In March delivery takes up to fifteen working days, so I cannot promise next week. Wilda will tell you the day. The display stand is 40 euros plus VAT and not part of the box.
> Greetings from the seed room, Wilda

From COMPANY.md and the recipe. It names the price, promises no date and mentions the stand.

## German labels

| English | German |
|---|---|
| COMPANY.md, STATUS.md, DECISIONS.md, FACTS.md | FIRMA.md, STAND.md, ENTSCHEIDUNGEN.md, ZAHLEN.md |
| recipes/, sources/ | rezepte/, quellen/ |
| Source, Last checked, Kept by | Quelle, Zuletzt geprüft, Gepflegt von |
| written by AI from (name)'s answers on (date), not yet read by (name) | von KI nach Angaben von (Name) geschrieben am (Datum), noch nicht gelesen von (Name) |
| What I get asked most, What I do, How I answer | Was ich am meisten gefragt werde, Was ich mache, So antworte ich |
| Coming up, Decided and why, For the AI | Was ansteht, Entschieden, und warum, Für die KI |
| start here, Where the rest is | hier anfangen, Wo der Rest steht |
| Decision, Why, Replaces, Replaced on | Entscheidung, Warum, Ersetzt, Ersetzt am |
| Prices and numbers: What, Value, How we know, Say it outside? | Preise und Zahlen: Was, Wert, Woher wir es wissen, Nach außen sagen? |
| confirmed, claimed, target, assumption, open | bestätigt, behauptet, Ziel, Annahme, offen |
| To do, Waiting for | Zu tun, Warten auf |
| Old, do not use | Alt, nicht mehr verwenden |
| Not settled yet | Noch nicht geklärt |
| OPEN, `[removed: private]` | OFFEN, `[entfernt: privat]` |
