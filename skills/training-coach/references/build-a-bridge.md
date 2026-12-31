# Build your own health bridge

For people who like to build. An iPhone app of your own that reads the Health data each morning and saves one small file the coach can read. Everyone else: the export plus one line each morning works well, skip this.

**Honest effort:** a weekend with a coding agent. You need a Mac with Xcode, an iPhone (the simulator has no real data and no background updates) and an Apple developer account. Check on Apple's page of supported capabilities whether HealthKit is included in the account you have. Apps signed with a free account stop working after about a week and have to be installed again.

**Try this first:** Apple's Shortcuts app has an action to find health samples. A shortcut you start each morning, which writes last night's sleep and resting heart rate into a text file, may be all you need. This route is untested. Phone and watch sleep may overlap in it, so check the result against the Health app.

## Spec to give to a coding agent

> Build a small iPhone app for my own use. It reads HealthKit (read only) and writes one JSON file. SwiftUI, no third-party packages, no analytics, no account.
>
> **First version:** one screen with the time of the last sync, the main values, and a "Sync now" button. On sync, write `health.json` into the app's own documents folder, and keep that file out of the iCloud backup. Add a share button, so I can send it to my computer with AirDrop, and turn on file sharing, so I can copy it with a cable. No server and no cloud.
>
> **Read:** sleep analysis, resting heart rate, HRV (SDNN), heart rate, breathing rate and wrist temperature during sleep, workouts, and the walking, running, cycling and swimming distances. Nothing else. Ask for permission with a clear reason text.
>
> **Rules for the data:** follow the list below. Write unit tests for each rule with invented samples.

**Where the data goes.** AirDrop or a cable keeps the file between your phone and your computer. Saving it to iCloud Drive or another cloud folder is more comfortable, but then your sleep, heart and workout data sits with that provider. Decide that on purpose. This app is for your own phone only: Apple's [rules for the App Store](https://developer.apple.com/app-store/review/guidelines/) (5.1.3, read in December 2026) do not allow apps to store personal health information in iCloud.

### File format

```json
{
  "generated_at": "2026-03-10T07:42:00+01:00",
  "time_zone": "Europe/Berlin",
  "nights": [
    {"wake_date": "2026-03-10", "start": "2026-03-09T23:20:00+01:00", "end": "2026-03-10T06:50:00+01:00",
     "asleep_hours": 7.1, "measure": "asleep", "source": "Watch", "complete": true}
  ],
  "resting_hr": [{"date": "2026-03-10", "value": 60, "measured_at": "2026-03-10T06:30:00+01:00"}],
  "hrv_sleep_mean": [{"date": "2026-03-10", "value": 50, "readings": 4}],
  "breathing_sleep_mean": [{"date": "2026-03-10", "value": 14.0}],
  "wrist_temp_c": [{"date": "2026-03-10", "value": 35.0}],
  "workouts": [
    {"start": "2026-03-09T18:05:00+01:00", "end": "2026-03-09T18:50:00+01:00", "type": "running",
     "minutes": 45, "km": 7.5, "avg_hr": 140, "max_hr": 160, "laps": 5}
  ],
  "errors": []
}
```

All values are invented round numbers. Send 35 days each time. Then the coach has its baseline in every file and a missed day repairs itself.

### Rules that prevent wrong but plausible numbers

1. **One night function for everything.** A night belongs to the date of waking up. Use an evening to noon window, adjustable for shift workers. Do not cut at midnight.
2. **One source per night.** Phone and watch record the same night. Prefer the watch. Merge overlapping pieces before you add them up. In bed is not asleep.
3. **Every value carries its own time.** "Newest value" can be weeks old. Never put it under "today" without its date.
4. **Local time with offset everywhere.** A date formatter that defaults to world time moves the date by one day for many users.
5. **Missing stays missing.** No value: leave it out or write null, never 0. A failed query goes into `errors`, not into an empty list, because an empty list reads as "did not train".
6. **iOS does not tell you about a refused read permission.** It looks like no data. If a type is always empty, ask the user to check the permissions.
7. **Compare the same kind of value.** Average only HRV readings taken while asleep, and compare them with the same. Not one reading with a daily average.
8. **Today is not part of the baseline.** Only complete days are.
9. **Half nights.** If sleep ends shortly before the sync, or the sync runs before the usual wake-up time, set `complete` to false.
10. **Distance depends on the sport.** Asking only for walking and running leaves cycling and swimming empty.

### Sync in the background, only as version two

- iOS decides when it runs. Promise nothing like "every hour". The button stays.
- While the phone is locked, the health store is encrypted and the app may not be able to read it. Sync when the user opens the app or unlocks the phone.
- Background delivery needs its own entitlement, observer queries set up at app start, and the completion handler called every time. If it is not called, iOS stops waking the app.
- Write the file to a temporary name and rename it, so nobody reads half a file.

### Only if you want a server

You rarely need one. If you do: encrypted connection, a login token kept in the iPhone keychain and never in the code, not reachable from the open internet, and no health values in the logs. Judge a file by `generated_at`, not by when it arrived.

## Connect it to the coach

Put the path of the file into `profile.md` under "Data". On each start the coach reads `generated_at`, then checks that last night is there and complete. If not, it treats the data as old and asks. Take the middle value of the 28 complete days before today as the usual one, with the same lines as in `health-data.md`.

Test the age check with a file that is several days old. In Python use `total_seconds()`, not `.seconds`.

Before you trust it, compare three nights and three workouts with the Health app by hand.
