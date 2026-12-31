# Getting and reading health data

Offer these in order of effort. Take the first that works for the user. More data does not make a better coach if it costs so much effort that they stop.

| Path | Effort | What it gives |
|---|---|---|
| 1. One line each morning | 20 seconds a day | A full answer. No measured baseline at first, but the log builds one. |
| 2. Apple Health export | 5 to 10 minutes, once a month | Real usual values for sleep, heart, breathing at night and training days. It is a snapshot, not a live feed. |
| 3. Own bridge app | a weekend and a Mac | Fresh data every morning. See `build-a-bridge.md`. |

**The combination that suits most people:** one export to learn what is usual for them, then one line each morning, with last night's sleep and resting heart rate read off the phone. Repeat the export every four weeks. Say this openly, because nobody wants to export every morning.

## Apple Health export

Steps for the user, on the iPhone:
1. Open **Health** and tap the profile picture at the top right.
2. Scroll down and tap **Export All Health Data**. (German: "Alle Gesundheitsdaten exportieren".)
3. Wait. With years of watch data this takes several minutes.
4. Send the zip to the computer, for example with AirDrop, and tell me where it is.

The export always holds everything, so it can be large and very private. The script reads it on this computer and keeps only sleep, resting heart rate, HRV, breathing and wrist temperature at night, and workouts of the last nine weeks. Never open or print the XML yourself: it can have millions of lines. Suggest deleting the zip afterwards. Leave the deleting to the user.

Run the script from this skill's folder:

```
python3 scripts/health_summary.py /path/to/export.zip --out ~/training-coach/data
```

It needs Python 3.9 or newer and nothing else. On Windows the command is usually `py` instead of `python3`. A large export can take a minute. Options:
- `--sleep-window 9-19` if the main sleep is during the day. Default is 20 to 12.
- `--tz Europe/Berlin` with the user's home time zone, only if they told you where they live. The clock of this computer is not proof. Without it, the export's own time zone is used, and times can be an hour off after a clock change, or more after travel.
- `--sleep-source watch` if two sources disagree and the user told you which one is right.
- `--days 28` for a longer table, `--json` for structured output.

**If the script cannot run** (no Python, upload too large, chat app without files), use screenshots. If they cannot send images either, let them type last night's sleep and resting heart rate, and go by what they call normal. Do not try to repair the user's computer for this.

## How to read the summary

- Read "Read this first" before the numbers.
- **newest / measured:** each value has its own date. Only a value from today may count as a sign today.
- **usual 28 d:** the middle value of the complete days before the export. The export day is left out, so half a day never distorts it. "Provisional" means 7 to 13 days: use it, but say so. "Too few days" means do not compare.
- **clearly off from:** the line where a difference counts as a sign for this person. It is the usual value plus or minus 1.5 times their normal spread, at least 1 hour of sleep, 4 beats, 10 percent of HRV, 1 breath a minute, or half a degree of wrist temperature. These are starting values, not science. The user may move them.
- **today:** "clearly off", "normal for you" or "unknown". Unknown means ask, not fine.
- Today's resting heart rate can still change during the day.
- **"Clearly off at the end of the data"** is the line to look at first when the export is a few days old. It is a reason to hold back a hard session and to ask, not a statement about today.
- **Resting heart rate, breathing and wrist temperature up together** can come before someone feels ill. Ask about sore throat, fever and cough. Do not say they are ill. Alcohol, heat, stress and the menstrual cycle can move these values too.
- **Weekdays by type** and the weekday of the longest session show which days work in real life. Compare them with the plan.
- If the last 7 days differ from the 28 day value, mention the direction once. The 28 days include those 7.

What the script already takes care of, so do not correct it again: a night counts for the day the person woke up, also across midnight and clock changes. If phone, watch and apps recorded the same night, it uses one source, preferring the one with sleep stages. Nights where another source says at least an hour more are left out of the usual value and reported. Last night is "unknown" when it is disputed or may be incomplete. The same workout from two apps counts once. HRV uses only readings while asleep, because awake readings cannot be compared with them. With fewer than seven such nights it shows a whole-day average instead, which never counts as a sign. Breathing uses only readings during the recorded night. Nights with only time in bed stay out of the usual sleep. If nearly all nights are like that, the row is called "Time in bed" and compares only time in bed. A sleep on the evening of the export is left out, because the night was not over. Device names are replaced by "watch", "phone" or "app", because they often hold a person's name.

What it cannot know: weights, reps and effort, whether a steady average hides intervals, and why a day is empty. Ask.

## Screenshots, any watch or ring

Ask for the week view of sleep, resting heart rate and workouts, plus HRV if they have it. Then:
1. Read back each value with its date in a small table and ask for a check. Misread digits look plausible.
2. Seven days give a provisional usual value, not more.
3. Use one app per value. Two apps measure sleep and HRV differently, so a switch looks like a change in the body.

## Files from other apps

Garmin, Oura, Whoop, Fitbit and others offer their own exports. The formats change, so look at the header and a few rows before you interpret anything. Then apply the same rules: check the unit, use local dates, count a night for the wake-up day, leave missing days empty, exclude today from the usual value. If the app also writes to Apple Health, the Apple export is simpler. On Android use screenshots or the app's own export.

## No device

Nothing is missing for a good answer. Sleep, soreness, recent sessions and mood cover most of the table. Say once that you do not know their normal yet. After about two weeks of check-ins in `log.md`, take the middle of their reported sleep as their usual value and write it into `rules.md`.
