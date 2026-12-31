# Writing and fitting the page

## The boxes

Words per slot, without source line. `new` prints these numbers for the page you set up, already adjusted for long words, paper, smallest type and strip. Aim for the upper half. A page below the plan has a gap, a page above it may need a second sheet, and without a browser nobody sees either.

| Slot | Normal type | Large type | Job |
|---|---|---|---|
| Big headline | up to 9 | up to 8 | what happened, with a verb |
| Line under it | 12 to 18 | none | why it touches this reader |
| Big story | 110 to 135 | 85 to 105 | news, how or why, what nobody knows yet, "For you" |
| Short stories | three, 36 to 44 each | two, 45 to 55 each | what happened, and the reason behind it |
| Short headlines | up to 7 | up to 7 | the news of that story |
| Useful box | 24 to 34 | 30 to 40, instead of the light item | dates, a small table, a checklist, tomorrow's weather |
| Light item | 26 to 36 | 32 to 42 | one true, odd, sourced find, and why it is so |
| Note at the bottom | up to 34 | up to 24 | how the page was made |

By hand, without the script: German and other languages with long words take 85 percent of each number, Letter paper 88 percent. A strip of 35 mm or more costs one story. If the smallest readable type is 16 pt, take 70 percent.

In large type the stories run across the page, one below the other, so only the sum of words counts: give a longer explanation the room a shorter one leaves. A slot with nothing good in it disappears. Give its words to the others.

The page picks the largest type that fits, 10 to 12 points in normal and 13.5 to 17 in large type, then opens up the lines.

In `page.html` replace every `[[...]]` in the reader's language. English and German are built in. For any other language translate `data-labels` and `data-bar` in the `<html>` tag. `lang` must be right, since hyphenation depends on it. A small table works inside a `<div class="body" data-slot="box">`.

## Each story

**Start with what happened, not with a title or a committee.**
Weak: "Maria Holm, Deputy Head of the Regional Board for Water, convened a meeting."
Better: "Tap water in three towns may get harder this summer. The regional board named them on Tuesday."

**Go one step past the headline.**
Weak: "The city announced new bike lanes."
Better: "Two of the five bike lanes promised last spring are open. If you ride to the station, the river route is the one that works."

**Explain it.** A story needs one thing the reader can tell somebody at lunch: how it works, why it happened, why it was hard, what changed. Use a comparison from their own field.
Weak: "The museum shows the restored lighthouse lamp. It can be seen until June."
Better: "The restored lamp weighs as much as two cars, yet one finger can turn it, because it floats in a ring of liquid mercury. That is how a small clockwork kept it moving all night."
If your claims do not hold such a fact, go back and check one. Never fill the gap from memory.

**Give a verdict.** One to three plain words above the headline, for example "Ignore", "Keep an eye on", "Do something". Use words that suit the reader and the purpose. For a page that is meant as pleasure, a simple topic label is enough. Large type has no such line. The verdict is your opinion, the facts below are not.

**"For you" is one line** with something to do, check, ask or tell. Do not add a fact there that has no claim. If there is honestly nothing to do, "You can skip this one" is a good line. Drop the line if it would only be filler.

**Say when it happened, in the first two sentences.** The small date in the source line is not enough. Older news is fine if you say so: "First reported in March. New this week: the court set a date." In "Coming up", list only dates after the day they read the page.

**Say what nobody knows yet.** "Not known yet: the board has not named an end date" is useful and honest. The big story needs such a line, the others when it matters. A number that a source calls preliminary is printed as preliminary.

**One reader.** Explain only the terms this reader would stumble over. That includes the short names of sources and technical measures. Do not explain what an expert knows, tell them the detail that experts like: the year, the length, the part that broke. A story for a child gets the most words of the short ones: what the thing is, what happened, why, in short sentences, then something to try, guess or argue about that is more than a quiz question. When you cut, cut elsewhere first.

**Units.** Use the reader's units first in every story. If they or the source use the other system, put that in brackets: "12 km (7.5 miles)". A converted number is your own arithmetic, so give it an `own` claim, or write both into the claim text.

**Light, not silly.** Fun comes from one real, sourced absurdity in its own place. No puns on every headline, no invented banter or horoscope. If you run a small quiz, a made-up headline must be revealed as made up in the answer.

**Own words.** Close the source and write from the claims. If a sentence follows the source's order and wording, write it again. Quotes are rare, short and exact.

**One home per fact.** Read the page once just for repeats.

## When it does not fit

The script reports the type size it reached, the free space and the height of each item.

Too long: in large type cut anywhere. In normal type and the "loud" look a row is as tall as its tallest story, so cut that one. In the "calm" look compare the left column (big story plus extras) with the right one (short stories) and cut the taller one. Cut in this order: weakest detail, second example, repeated context. Keep the main fact, who said it, and what it means. About 7 words less in the tallest short story save one line. In the big story it takes about 20, since its text runs in columns.

Do not lower the smallest type size, line spacing or margins, and do not add facts while cutting. After cutting, run the check again and reread the changed sentences next to the claims. A cut can remove an exception.

Too wide: a long word in a headline. Choose a shorter word, or put `&shy;` where it may break. A browser shrinks the whole page to fit one wide word and does not tell you.

Too empty: more than about 20 mm looks unfinished. Add a checked how or why to the thinnest story, or a story you had cut. After every round of cuts look again, since it is easy to cut too much. Do not pad.

## Last read

Look at the picture of the page, not only at the numbers. If there is no picture, compare the word counts of neighbouring stories instead.

- Is one thing clearly the biggest?
- Is there a gap, or a story that only states a fact?
- In normal type: are neighbouring stories about the same height?
- Would this reader read each paragraph over coffee, or does it sound like a report?
- Any brackets, empty boxes, wrong dates, or a claim about the paper itself that is not true yet?
- Is the masthead date the day they read it?
- Is every house rule kept, also in headlines, source titles and units?
- Could the page lie on a table without giving away anything private about the reader?
