#!/usr/bin/env python3
"""Turn an Apple Health export into a short daily summary for a training decision.

    python3 health_summary.py export.zip
    python3 health_summary.py export.zip --out ~/training-coach/data
    python3 health_summary.py export.zip --sleep-window 9-19     (night shifts)
    python3 health_summary.py export.zip --sleep-source watch    (sources disagree)

Reads the zip, the unpacked folder or the .xml file. Keeps about the last nine
weeks and looks only at sleep, resting heart rate, heart rate variability (HRV),
breathing rate and wrist temperature at night, and workouts. Standard library only, Python 3.9 or newer. It opens no network
connection, never changes or copies the export, and leaves out device names.
"""

import argparse
import json
import os
import re
import sys
import zipfile
from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone
from statistics import mean, median
from xml.parsers import expat

try:
    from zoneinfo import ZoneInfo
except ImportError:  # Python 3.8 or older
    ZoneInfo = None

KEEP_DAYS = 63             # how far back we read
SESSION_GAP_H = 2          # a longer wake phase starts a new block of sleep
JOIN_GAP_H = 3             # blocks further from the main sleep than this are naps
MIN_DAYS = 7               # fewer days than this in 28: no baseline
SOLID_DAYS = 14            # fewer than this: baseline is provisional
# Smallest difference that counts as "clearly" off, even for very steady people.
FLOOR = {"sleep": 1.0, "resting_hr": 4.0, "hrv_share": 0.10, "breathing": 1.0, "wrist_temp": 0.5}
PLAUSIBLE = {"resting_hr": (25, 130), "hrv": (2, 400), "breathing": (5, 40), "wrist_temp": (25, 43)}
HIGH_IS_WORSE = ("resting_hr", "breathing", "wrist_temp")

SLEEP = "HKCategoryTypeIdentifierSleepAnalysis"
RHR = "HKQuantityTypeIdentifierRestingHeartRate"
HRV = "HKQuantityTypeIdentifierHeartRateVariabilitySDNN"
BREATHING = "HKQuantityTypeIdentifierRespiratoryRate"
WRIST_TEMP = "HKQuantityTypeIdentifierAppleSleepingWristTemperature"
VALUES = {RHR: "resting_hr", HRV: "hrv", BREATHING: "breathing", WRIST_TEMP: "wrist_temp"}
STAGES = {"AsleepCore": "core", "AsleepDeep": "deep", "AsleepREM": "rem"}
TO_KM = {"km": 1.0, "m": 0.001, "mi": 1.609344, "yd": 0.0009144, "ft": 0.0003048}
TO_MIN = {"min": 1.0, "s": 1 / 60, "sec": 1 / 60, "hr": 60.0, "h": 60.0}
HOUR = 3600.0


class ExportError(Exception):
    """A problem the user can act on."""


# ---------- reading ----------

def open_export(path):
    """Return (binary stream, size) of the main XML file.

    The file name inside the zip depends on the phone's language, so we look at
    the content instead of the name.
    """
    path = os.path.expanduser(path)
    if not os.path.exists(path):
        raise ExportError("There is no file at %s" % path)
    if os.path.isdir(path):
        found = []
        for folder, _, names in os.walk(path):
            found += [os.path.join(folder, n) for n in names if n.lower().endswith(".xml")]
        for name in sorted(found, key=os.path.getsize, reverse=True):
            with open(name, "rb") as f:
                if b"<HealthData" in f.read(1 << 20):
                    return open(name, "rb"), os.path.getsize(name)
        raise ExportError("No Apple Health export found in this folder.")
    if zipfile.is_zipfile(path):
        archive = zipfile.ZipFile(path)
        infos = [i for i in archive.infolist() if i.filename.lower().endswith(".xml")]
        for info in sorted(infos, key=lambda i: i.file_size, reverse=True):
            with archive.open(info) as f:
                if b"<HealthData" in f.read(1 << 20):
                    return archive.open(info), info.file_size
        raise ExportError("This zip holds no Apple Health export. Expected the file "
                          "from Health app > profile picture > Export All Health Data.")
    if path.lower().endswith(".zip"):
        raise ExportError("The zip is damaged or not fully copied. Export or copy it again.")
    return open(path, "rb"), os.path.getsize(path)


def clean_chunks(stream):
    """Yield the XML without its DOCTYPE and without illegal control characters.

    Some iOS versions wrote a broken DOCTYPE, and some apps store control
    characters in names. Both stop a strict parser on an otherwise fine file.
    """
    bad = bytes(b for b in range(32) if b not in (9, 10, 13))
    head = b""
    while b"<HealthData" not in head:
        chunk = stream.read(1 << 16)
        if not chunk or len(head) > (1 << 21):
            raise ExportError("This file is not an Apple Health export.")
        head += chunk
    start = head.find(b"<!DOCTYPE")
    if start >= 0:
        head = head[:start] + head[head.index(b"<HealthData"):]
    yield head.translate(None, bad)
    while True:
        chunk = stream.read(1 << 20)
        if not chunk:
            return
        yield chunk.translate(None, bad)


def parse_time(text):
    return datetime.strptime(text.strip(), "%Y-%m-%d %H:%M:%S %z")


def number(text):
    try:
        return float(text)
    except (TypeError, ValueError):
        return None


class Reader:
    """Streams the file and keeps only what we need, so memory stays small."""

    def __init__(self, default_zone, now):
        self.default_zone = default_zone
        self.exported = None
        self.now = now
        self.cutoff = (now - timedelta(days=KEEP_DAYS)).strftime("%Y-%m-%d")
        self.sleep, self.workouts = [], []
        self.values = {name: [] for name in VALUES.values()}
        self.unreadable = 0
        self.current = None
        self.labels = {}

    def run(self, stream, size):
        parser = expat.ParserCreate()
        parser.StartElementHandler = self.start
        parser.EndElementHandler = self.end
        done, step = 0, 0
        try:
            for chunk in clean_chunks(stream):
                parser.Parse(chunk, False)
                done += len(chunk)
                if size > (200 << 20) and done * 10 // size > step:
                    step = done * 10 // size
                    print("  read %d%%" % min(100, step * 10), file=sys.stderr)
            parser.Parse(b"", True)
        except expat.ExpatError as e:
            # Records are sorted by type. A half-read file would look like
            # "no workouts", so stop instead of reporting a part.
            raise ExportError("The export breaks off or is damaged (%s). Make a new export." % e)

    def start(self, tag, a):
        if tag == "Record":
            if (a.get("type") == SLEEP or a.get("type") in VALUES) and a.get("endDate", "") >= self.cutoff:
                self.current = (tag, a, {}, [])
        elif tag == "Workout":
            if a.get("endDate", "") >= self.cutoff:
                self.current = (tag, a, {}, [])
        elif tag == "MetadataEntry":
            if self.current:
                self.current[2][a.get("key")] = a.get("value")
        elif tag == "WorkoutStatistics":
            if self.current:
                self.current[3].append(a)
        elif tag == "ExportDate":
            try:
                self.exported = parse_time(a.get("value", ""))
                self.cutoff = (self.exported - timedelta(days=KEEP_DAYS)).strftime("%Y-%m-%d")
            except ValueError:
                pass

    def end(self, tag):
        if self.current and tag == self.current[0]:
            _, a, meta, stats = self.current
            self.current = None
            try:
                self.keep(tag, a, meta, stats)
            except (KeyError, ValueError):
                self.unreadable += 1

    def zone(self, meta, written):
        """The zone the record was made in. The export itself writes every time in
        one zone, usually the one the phone was in when it exported."""
        name = meta.get("HKTimeZone")
        if name and ZoneInfo:
            try:
                return ZoneInfo(name)
            except Exception:
                pass
        return self.default_zone or written.tzinfo

    def label(self, name, device):
        """"watch", "phone" or "app" instead of a name: device names often hold the
        owner's name. A second one of a kind becomes "watch 2"."""
        if name not in self.labels:
            text = name.lower() + " " + device.lower()
            kind = "watch" if "watch" in text else "phone" if "phone" in text else "app"
            same = sum(v.split()[0] == kind for v in self.labels.values())
            self.labels[name] = kind if not same else "%s %d" % (kind, same + 1)
        return self.labels[name]

    def keep(self, tag, a, meta, stats):
        t0, t1 = parse_time(a["startDate"]), parse_time(a["endDate"])
        zone = self.zone(meta, t0)
        rec = {"t0": t0.timestamp(), "t1": t1.timestamp(), "zone": zone,
               "source": self.label(a.get("sourceName", "unknown"), a.get("device", ""))}
        if rec["t1"] < rec["t0"]:
            raise ValueError("ends before it starts")
        if tag == "Workout":
            self.workouts.append(self.workout(rec, a, stats))
            return
        if a["type"] == SLEEP:
            rec["kind"] = a["value"].replace("HKCategoryValueSleepAnalysis", "")
            rec["watch"] = rec["source"].startswith("watch")
            self.sleep.append(rec)
            return
        name = VALUES[a["type"]]
        value = float(a["value"])
        if name == "wrist_temp" and "F" in a.get("unit", ""):
            value = (value - 32) / 1.8
        low, high = PLAUSIBLE[name]
        if not low <= value <= high:
            raise ValueError("implausible")
        rec["value"] = value
        self.values[name].append(rec)

    @staticmethod
    def workout(rec, a, stats):
        length = number(a.get("duration"))
        if length is not None:
            length *= TO_MIN.get(a.get("durationUnit", "min"), 1.0)
        rec["minutes"] = length if length else (rec["t1"] - rec["t0"]) / 60
        kind = a["workoutActivityType"].replace("HKWorkoutActivityType", "")
        rec["type"] = re.sub(r"(?<=[a-z])(?=[A-Z])", " ", kind).lower()
        rec["avg_hr"] = rec["max_hr"] = None
        km = (number(a.get("totalDistance")) or 0) * TO_KM.get(a.get("totalDistanceUnit"), 0)
        for s in stats:
            if s.get("type") == "HKQuantityTypeIdentifierHeartRate":
                rec["avg_hr"], rec["max_hr"] = number(s.get("average")), number(s.get("maximum"))
            elif s.get("type", "").startswith("HKQuantityTypeIdentifierDistance"):
                km = max(km, (number(s.get("sum")) or 0) * TO_KM.get(s.get("unit"), 0))
        rec["km"] = km or None
        return rec


# ---------- time helpers ----------

def local(ts, zone):
    return datetime.fromtimestamp(ts, timezone.utc).astimezone(zone)


def merge(intervals):
    out = []
    for t0, t1 in sorted(intervals):
        if out and t0 <= out[-1][1]:
            out[-1][1] = max(out[-1][1], t1)
        else:
            out.append([t0, t1])
    return out


def total(intervals):
    return sum(t1 - t0 for t0, t1 in intervals) / HOUR


# ---------- sleep ----------

def night_date(ts, zone, window):
    """Wake-up date of the main sleep window this moment falls in, or None."""
    moment = local(ts, zone)
    hour = moment.hour + moment.minute / 60
    start, end = window
    if start < end:
        return moment.date() if start <= hour < end else None
    if hour >= start:
        return moment.date() + timedelta(days=1)
    return moment.date() if hour < end else None


def blocks_of(records):
    """Join the sleep segments of one source into blocks."""
    blocks = []
    for t0, t1 in merge([(r["t0"], r["t1"]) for r in records]):
        if blocks and t0 - blocks[-1][-1][1] <= SESSION_GAP_H * HOUR:
            blocks[-1].append([t0, t1])
        else:
            blocks.append([[t0, t1]])
    return blocks


def split_nights(records, window):
    """One source: {wake-up date: main sleep segments} and {date: nap hours}."""
    by_date, naps = defaultdict(list), defaultdict(float)
    for block in blocks_of(records):
        zone = next(r["zone"] for r in records if r["t0"] == block[0][0])
        middle = (block[0][0] + block[-1][1]) / 2
        date = night_date(middle, zone, window)
        if date:
            by_date[date].append((block, zone))
        else:
            naps[local(middle, zone).date()] += total(block)
    nights = {}
    for date, blocks in by_date.items():
        blocks.sort(key=lambda b: b[0][0][0])
        i = max(range(len(blocks)), key=lambda k: total(blocks[k][0]))
        first = last = i
        while first > 0 and blocks[first][0][0][0] - blocks[first - 1][0][-1][1] <= JOIN_GAP_H * HOUR:
            first -= 1
        while last + 1 < len(blocks) and blocks[last + 1][0][0][0] - blocks[last][0][-1][1] <= JOIN_GAP_H * HOUR:
            last += 1
        for k, (block, zone) in enumerate(blocks):
            if not first <= k <= last:
                naps[local(block[0][0], zone).date()] += total(block)
        nights[date] = ([seg for b in blocks[first:last + 1] for seg in b[0]], blocks[i][1])
    return nights, naps


def build_nights(records, window):
    """One result per wake-up date, taken from one source.

    Phone, watch and apps often record the same night. Adding them doubles the
    sleep, mixing them makes stages that do not fit the total.
    """
    found, naps = defaultdict(list), defaultdict(float)
    for measure in ("asleep", "in_bed"):
        groups = defaultdict(list)
        for r in records:
            if (r["kind"].startswith("Asleep") if measure == "asleep" else r["kind"] == "InBed"):
                groups[r["source"]].append(r)
        for source, recs in groups.items():
            nights, source_naps = split_nights(recs, window)
            if measure == "asleep":
                for date, hours in source_naps.items():
                    naps[date] = max(naps[date], hours)
            for date, (segments, zone) in nights.items():
                t0, t1 = segments[0][0], segments[-1][1]
                inside = [r for r in recs if r["t0"] < t1 and r["t1"] > t0]
                stages = {}
                for kind, name in STAGES.items():
                    hours = total(merge([(r["t0"], r["t1"]) for r in inside if r["kind"] == kind]))
                    if hours:
                        stages[name] = round(hours, 1)
                found[date].append({
                    "date": date, "hours": total(segments), "measure": measure,
                    "source": source, "t0": t0, "t1": t1, "zone": zone, "stages": stages,
                    "segments": segments,
                    "rank": (measure == "asleep", bool(stages), any(r["watch"] for r in inside)),
                })
    result = {}
    for date, options in found.items():
        best = max(options, key=lambda n: (n["rank"], n["hours"]))
        rival = max((n for n in options if n["measure"] == best["measure"]), key=lambda n: n["hours"])
        best["rival"] = rival if rival["hours"] - best["hours"] >= 1 else None
        result[date] = best
    return result, {d: h for d, h in naps.items() if h >= 0.25}


# ---------- heart ----------

def main_source(records, anchor):
    """The source with the most days lately. Mixing devices fakes a trend."""
    days = defaultdict(set)
    for r in records:
        date = local((r["t0"] + r["t1"]) / 2, r["zone"]).date()
        if 0 <= (anchor - date).days <= 28:
            days[r["source"]].add(date)
    return max(days, key=lambda s: (len(days[s]), s)) if days else None


def daily_resting(records, source):
    newest = {}
    for r in records:
        if r["source"] == source:
            date = local((r["t0"] + r["t1"]) / 2, r["zone"]).date()
            if date not in newest or r["t1"] >= newest[date][0]:
                newest[date] = (r["t1"], r["value"])
    return {d: v for d, (_, v) in newest.items()}


def daily_hrv(records, source, nights):
    """Average of the readings taken while asleep. A reading while awake and a
    whole-day average are different things, so one method is used throughout."""
    readings = sorted((r["t0"], r["value"], r["zone"]) for r in records if r["source"] == source)
    asleep = {}
    for date, night in nights.items():
        if night["measure"] != "asleep":
            continue
        values = [v for t, v, _ in readings if any(t0 <= t <= t1 for t0, t1 in night["segments"])]
        if values:
            asleep[date] = mean(values)
    if len(asleep) >= MIN_DAYS:
        return asleep, "during sleep"
    days = defaultdict(list)
    for t, v, zone in readings:
        days[local(t, zone).date()].append(v)
    return {d: mean(v) for d, v in days.items()}, "whole day"


def nightly_breathing(records, source, nights):
    """Average of the readings inside the recorded night. Awake readings do not compare."""
    found = {}
    for date, night in nights.items():
        values = [r["value"] for r in records if r["source"] == source and
                  any(t0 <= (r["t0"] + r["t1"]) / 2 <= t1 for t0, t1 in night["segments"])]
        if values:
            found[date] = mean(values)
    return found


def nightly_temp(records, source, window, last_day):
    """Average per night. The watch writes one value for the whole night."""
    found = defaultdict(list)
    for r in records:
        date = night_date((r["t0"] + r["t1"]) / 2, r["zone"], window)
        if date and date <= last_day and r["source"] == source:
            found[date].append(r["value"])
    return {d: mean(v) for d, v in found.items()}


# ---------- baselines ----------

def baseline(values, anchor):
    """Own usual value from the complete days before the anchor day. The anchor day
    itself is left out, missing days stay missing."""
    def window(n):
        days = [anchor - timedelta(days=i) for i in range(1, n + 1)]
        return [values[d] for d in days if d in values]
    week, month = window(7), window(28)
    out = {"median_7d": median(week) if week else None, "days_7d": len(week),
           "median_28d": median(month) if month else None, "days_28d": len(month)}
    if month:
        out["spread"] = 1.4826 * median([abs(v - out["median_28d"]) for v in month])
    out["quality"] = ("solid" if len(month) >= SOLID_DAYS else
                      "provisional" if len(month) >= MIN_DAYS else "too few days")
    return out


def describe(name, values, anchor, today):
    base = baseline(values, anchor)
    out = {"baseline": base, "latest": None, "sign": "unknown", "line": None, "days_off_in_a_row": 0}
    high = name in HIGH_IS_WORSE

    def off(value):
        return value >= out["line"] if high else value <= out["line"]
    if base["quality"] != "too few days":
        usual = base["median_28d"]
        floor = usual * FLOOR["hrv_share"] if name == "hrv" else FLOOR[name]
        margin = max(floor, 1.5 * base["spread"])
        out["line"] = usual + margin if high else usual - margin
    past = [d for d in values if d <= today]
    if past:
        date = max(past)
        out["latest"] = {"date": date, "value": values[date], "age_days": (today - date).days}
        if out["line"] is not None:
            if date == today:
                out["sign"] = "clearly off" if off(values[date]) else "normal for you"
            while date in values and off(values[date]):
                out["days_off_in_a_row"] += 1
                date -= timedelta(days=1)
    return out


# ---------- workouts ----------

def same_workout(a, b):
    """One run is often saved by the watch and by an app. A short warm-up of another
    kind inside a long session is not a double."""
    if (a["t0"], a["t1"], a["type"]) == (b["t0"], b["t1"], b["type"]):
        return True
    if a["source"] == b["source"]:
        return False
    shared = min(a["t1"], b["t1"]) - max(a["t0"], b["t0"])
    spans = sorted(max(1.0, w["t1"] - w["t0"]) for w in (a, b))
    return shared > 0.5 * (spans[0] if a["type"] == b["type"] else spans[1])


def build_workouts(records):
    """Of doubles the longest counts. One with heart rate replaces it only if it is
    nearly as long, so that a partial recording never hides a long session."""
    kept, doubles = [], 0  # kept: [longest recording, the one to show]
    for w in sorted(records, key=lambda w: (-w["minutes"], w["avg_hr"] is None)):
        w["date"] = local(w["t0"], w["zone"]).date()
        twin = next((k for k in kept if same_workout(w, k[0])), None)
        if twin is None:
            kept.append([w, w])
            continue
        doubles += 1
        if twin[1]["avg_hr"] is None and w["avg_hr"] is not None and w["minutes"] >= 0.8 * twin[0]["minutes"]:
            twin[1] = w
    return sorted((k[1] for k in kept), key=lambda w: w["t0"]), doubles


def habits(workouts, anchor):
    """What the last eight full weeks looked like, to confirm with the user."""
    recent = [w for w in workouts if 1 <= (anchor - w["date"]).days <= 56]
    if not recent:
        return None
    weeks = [0] * 8
    days = {w["date"] for w in recent}
    for d in days:
        weeks[((anchor - d).days - 1) // 7] += 1
    ordered = [anchor - timedelta(days=57)] + sorted(days) + [anchor]
    gap = max((b - a).days - 1 for a, b in zip(ordered, ordered[1:]))
    types = [t for t, _ in Counter(w["type"] for w in recent).most_common(6)]
    # Which weekday carries the long session, week by week. A plan from outside often disagrees.
    moving = next((t for t in types if any(w["km"] for w in recent if w["type"] == t)), None)
    longest = {}
    for w in recent:
        if w["type"] == moving:
            week = w["date"] - timedelta(days=w["date"].weekday())
            if week not in longest or w["minutes"] > longest[week]["minutes"]:
                longest[week] = w
    km = {}
    for t in types:
        blocks = [0.0] * 4
        for w in workouts:
            age = (anchor - w["date"]).days
            if w["type"] == t and w["km"] and 0 <= age < 28:
                blocks[age // 7] += w["km"]
        if any(blocks):
            km[t] = [round(b, 1) for b in blocks]
    return {"training_days_per_week_newest_first": weeks,
            "weekdays_by_type": {t: dict(Counter(w["date"].strftime("%a") for w in recent
                                                 if w["type"] == t).most_common()) for t in types},
            "longest_session_weekday": {"type": moving, "days": dict(Counter(
                w["date"].strftime("%a") for w in longest.values()).most_common())} if moving else None,
            "km_per_7_days_newest_first": km,
            "median_minutes": round(median(w["minutes"] for w in recent)),
            "longest_gap_days": max(0, gap)}


def days_to_ask_about(sleep, workouts, anchor):
    """Up to three clearly different recent mornings for the calibration round."""
    days = [anchor - timedelta(days=i) for i in range(1, 22)]
    picks, used = [], set()
    slept = [d for d in days if sleep.get(d, 0) >= 3]  # shorter is mostly a nap or a gap
    if len(slept) < 3:
        return picks

    def add(date, why):
        if date and date not in used:
            used.add(date)
            picks.append({"date": date, "why": why})
    shortest = min(slept, key=lambda d: sleep[d])
    if sleep[shortest] <= median(sleep[d] for d in slept) - 0.75:
        add(shortest, "shortest night")
    loads = defaultdict(float)
    for w in workouts:
        loads[w["date"]] += w["minutes"] * (w["avg_hr"] or 110) / 100
    after = [d for d in slept if loads.get(d - timedelta(days=1)) and d not in used]
    if after:
        add(max(after, key=lambda d: loads[d - timedelta(days=1)]), "after the biggest training day")
    calm = [d for d in slept if d not in used and not loads.get(d - timedelta(days=1))]
    add(max(calm or [d for d in slept if d not in used], key=lambda d: sleep[d]), "well slept")
    return picks


# ---------- putting it together ----------

def summarise(reader, now, window, sleep_source=None):
    exported = reader.exported or now
    zone = reader.default_zone or exported.tzinfo
    today, anchor = now.astimezone(zone).date(), exported.astimezone(zone).date()
    notes = []

    if sleep_source:
        known = sorted({r["source"] for r in reader.sleep})
        if sleep_source not in known:
            raise ExportError("No sleep from '%s'. Sleep sources here: %s" % (sleep_source, ", ".join(known) or "none"))
        reader.sleep = [r for r in reader.sleep if r["source"] == sleep_source]
    nights, naps = build_nights(reader.sleep, window)
    # A nap on the evening of the export falls into the next night, which the export cannot know.
    nights = {d: n for d, n in nights.items() if d <= min(today, anchor)}
    lately = [n for d, n in nights.items() if 0 <= (anchor - d).days <= 28]
    counts = Counter(n["measure"] for n in lately)
    measure = "in_bed" if counts["asleep"] < 3 and counts["in_bed"] > counts["asleep"] else "asleep"
    disputed = sorted(d for d, n in nights.items() if n["rival"] and 0 <= (anchor - d).days <= 28)
    sleep_values = {d: n["hours"] for d, n in nights.items()
                    if n["measure"] == measure and (d not in disputed or d == anchor)}
    sleep = describe("sleep", sleep_values, anchor, today)
    if measure == "in_bed" and lately:
        notes.append("Only time in bed was recorded, not sleep. Real sleep is shorter.")
    elif counts["in_bed"]:
        notes.append("%d night(s) hold only time in bed, no measured sleep. They are left out of the usual value."
                     % counts["in_bed"])

    last = nights.get(anchor)
    if last:
        usual = sleep["baseline"]["median_28d"] or 7.0
        since = (exported.timestamp() - last["t1"]) / HOUR
        wakes = [(local(n["t1"], n["zone"]).hour + local(n["t1"], n["zone"]).minute / 60)
                 for n in lately if n["date"] != anchor]
        clock = exported.astimezone(zone)
        clock = clock.hour + clock.minute / 60
        early = clock < (median(wakes) if len(wakes) >= 3 else 6.0) - 1
        # More sleep can only improve a night, so a night that is already fine stays fine.
        short = last["hours"] <= (sleep["line"] if sleep["line"] is not None else 6.0)
        if (short and (since < 1 or early)) or last["hours"] < 0.5 * usual:
            last["incomplete"] = True
            sleep["sign"], sleep["days_off_in_a_row"] = "unknown", 0
            notes.append("The night to %s may be incomplete (%s recorded): a nap, a gap in the recording, or an "
                         "export before the sleep was over. Ask before calling it bad sleep."
                         % (anchor, hm(last["hours"])))
    if disputed:
        n = nights[disputed[-1]]
        if anchor in disputed:
            sleep["sign"], sleep["days_off_in_a_row"] = "unknown", 0
        notes.append("On %d night(s) two sources disagree by an hour or more. Latest, %s: %s from %s, %s from %s. "
                     "Such nights are left out of the usual value. Ask which one is right, then run again with "
                     "--sleep-source." % (len(disputed), disputed[-1], hm(n["hours"]), n["source"],
                                          hm(n["rival"]["hours"]), n["rival"]["source"]))
    long_naps = [d for d, h in naps.items() if h >= 3 and (anchor - d).days <= 28]
    if len(long_naps) >= 3:
        notes.append("%d long sleeps lie outside the main sleep window. Ask about shifts or travel, "
                     "then run again with --sleep-window." % len(long_naps))
    offsets = {local(n["t1"], n["zone"]).utcoffset() for n in lately}
    if len(offsets) > 1:
        notes.append("Nights were recorded with different clock offsets (travel or clock change). "
                     "Durations are real elapsed time.")

    source_of = {name: main_source(records, anchor) for name, records in reader.values.items()}
    rhr_values = daily_resting(reader.values["resting_hr"], source_of["resting_hr"])
    hrv_values, hrv_method = daily_hrv(reader.values["hrv"], source_of["hrv"], nights)
    extra_values = {"breathing": nightly_breathing(reader.values["breathing"], source_of["breathing"], nights),
                    "wrist_temp": nightly_temp(reader.values["wrist_temp"], source_of["wrist_temp"], window, anchor)}
    extra = {n: describe(n, v, anchor, today) for n, v in extra_values.items()}
    resting = describe("resting_hr", rhr_values, anchor, today)
    hrv = describe("hrv", hrv_values, anchor, today)
    if hrv_values and hrv_method == "whole day":
        hrv["sign"], hrv["days_off_in_a_row"] = "unknown", 0
        notes.append("HRV is a whole-day average here, with readings while awake. Do not count it as a sign.")
    if last and last.get("incomplete"):
        for m in [hrv, *extra.values()]:
            m["sign"], m["days_off_in_a_row"] = "unknown", 0

    metrics = {"sleep": sleep, "resting_hr": resting, "hrv": hrv, **extra}
    names = dict(NAMES, sleep="Time in bed") if measure == "in_bed" else NAMES
    recent_off = ["%s %s (%s)" % (names[k], "on 1 day" if m["days_off_in_a_row"] == 1 else
                                 "%d days in a row" % m["days_off_in_a_row"], ago(m["latest"]["age_days"]))
                  for k, m in metrics.items() if m["days_off_in_a_row"] and m["latest"]["age_days"] <= 3]
    if recent_off:
        notes.insert(0, "Clearly off at the end of the data: %s. If this is not from today, it is enough to hold "
                        "back a hard session until the person has answered, but it does not say how they are now."
                     % ", ".join(recent_off))
    body = Counter(m["latest"]["date"] - timedelta(days=i) for m in (resting, *extra.values())
                   for i in range(m["days_off_in_a_row"]))
    if any(n >= 2 and (today - d).days <= 3 for d, n in body.items()):  # up on the same day
        notes.insert(1, "Two or more of resting heart rate, breathing and wrist temperature are up together. Ask "
                        "about a sore throat, fever or cough before anything else. Alcohol, heat, stress or the "
                        "menstrual cycle can do this too.")

    for name, key in (("Resting heart rate", "resting_hr"), ("HRV", "hrv")):
        records, source = reader.values[key], source_of[key]
        newest = {}
        for r in records:
            newest[r["source"]] = max(newest.get(r["source"], 0), r["t1"])
        other = max(newest, key=newest.get) if newest else source
        if source and newest[other] - newest[source] > 48 * HOUR:
            notes.append("%s now comes from %s, but most days come from %s. The two are not mixed. "
                         "A new device needs about two weeks for its own usual value." % (name, other, source))

    workouts, doubles = build_workouts(reader.workouts)
    workouts = [w for w in workouts if w["t0"] <= now.timestamp()]
    if doubles:
        notes.append("%d workout(s) were saved twice and counted once." % doubles)
    if not any((anchor - w["date"]).days <= 7 for w in workouts):
        notes.append("No workout recorded in the 7 days before the export. That can also mean nothing was "
                     "tracked. Ask, do not assume rest.")
    if reader.unreadable:
        notes.append("%d record(s) were skipped because the value or time made no sense." % reader.unreadable)

    if reader.default_zone and reader.exported and \
            exported.utcoffset() != exported.astimezone(reader.default_zone).utcoffset():
        notes.append("The phone wrote this export at UTC%s, which does not fit --tz %s. Ask where they live, or "
                     "run again without --tz." % (exported.strftime("%z"), zone))
    age_h = (now - exported).total_seconds() / HOUR
    if reader.exported is None:
        notes.append("The file does not say when it was exported, so its age is unknown.")
    elif today != anchor:
        notes.append("This export is not from today. Use it for the usual values and ask about last night.")
    return {
        "today": today, "exported": exported, "exported_known": reader.exported is not None,
        "export_age_hours": age_h, "zone": str(zone),
        "sleep": dict(sleep, measure=measure, last_night=last), "resting_hr": resting,
        "hrv": dict(hrv, method=hrv_method), "breathing": extra["breathing"], "wrist_temp": extra["wrist_temp"],
        "sources": {**source_of,
                    "sleep": dict(Counter(n["source"] for n in lately).most_common())},
        "workouts": workouts, "habits": habits(workouts, anchor), "naps": naps,
        "days": [anchor - timedelta(days=i) for i in range(28, -1, -1)],
        "nights": nights, "rhr_values": rhr_values, "hrv_values": hrv_values,
        "extra_values": extra_values,
        "ask_about": days_to_ask_about(sleep_values, workouts, anchor), "notes": notes,
    }


# ---------- output ----------

NAMES = {"sleep": "Sleep", "resting_hr": "Resting heart rate", "hrv": "HRV",
         "breathing": "Breathing at night", "wrist_temp": "Wrist temperature at night"}


def hm(hours):
    minutes = int(round(hours * 60))
    return "%d:%02d h" % divmod(minutes, 60)


def ago(days):
    return "today" if days == 0 else "yesterday" if days == 1 else "%d days old" % days


def markdown(s, days):
    fmt = {"sleep": hm, "resting_hr": lambda v: "%.0f bpm" % v, "hrv": lambda v: "%.0f ms" % v,
           "breathing": lambda v: "%.1f a minute" % v, "wrist_temp": lambda v: "%.1f C" % v}
    names = dict(NAMES, hrv="HRV (%s)" % s["hrv"]["method"])
    if s["sleep"]["measure"] != "asleep":
        names["sleep"] = "Time in bed"
    extra = [k for k in ("breathing", "wrist_temp") if s["extra_values"][k]]
    out = ["# Health summary", ""]
    age = s["export_age_hours"]
    age = "%.0f hours" % age if age < 48 else "%.0f days" % (age / 24)
    out.append("Today: %s. Exported: %s. Dates use %s." % (
        s["today"], "%s, %s ago" % (s["exported"].strftime("%Y-%m-%d %H:%M"), age)
        if s["exported_known"] else "unknown", s["zone"]))
    out += ["", "## Newest value against the person's own usual", "",
            "| | newest | measured | usual 28 d | last 7 d | clearly off from | today |",
            "|---|---|---|---|---|---|---|"]
    for key in ["sleep", "resting_hr", "hrv"] + extra:
        m, f = s[key], fmt[key]
        base, new = m["baseline"], m["latest"]
        out.append("| %s | %s | %s | %s | %s | %s | %s |" % (
            names[key], f(new["value"]) if new else "no data",
            "%s, %s" % (new["date"], ago(new["age_days"])) if new else "",
            "%s (%d of 28 days, %s)" % (f(base["median_28d"]), base["days_28d"], base["quality"])
            if base["days_28d"] else "no data",
            "%s (%d of 7)" % (f(base["median_7d"]), base["days_7d"]) if base["days_7d"] else "no data",
            f(m["line"]) if m["line"] is not None else "not enough days", m["sign"]))
    night = s["sleep"]["last_night"]
    if night:
        stages = ", ".join("%s %.1f h" % (k, v) for k, v in night["stages"].items())
        out += ["", "Night to %s: %s to %s, source %s%s." % (
            night["date"], local(night["t0"], night["zone"]).strftime("%H:%M"),
            local(night["t1"], night["zone"]).strftime("%H:%M"), night["source"],
            "; stages are estimates: " + stages if stages else "")]
    if s["notes"]:
        out += ["", "## Read this first", ""] + ["- " + n for n in s["notes"]]
    by_day = defaultdict(list)
    for w in s["workouts"]:
        by_day[w["date"]].append("%s %s %.0f min%s%s" % (
            local(w["t0"], w["zone"]).strftime("%H:%M"), w["type"], w["minutes"],
            " %.1f km" % w["km"] if w["km"] else "",
            " avg %.0f max %.0f" % (w["avg_hr"], w["max_hr"]) if w["avg_hr"] and w["max_hr"] else ""))
    out += ["", "## Day by day", "", "Sleep is listed on the day the person woke up. Empty means not recorded.",
            "", "| date | sleep | resting | HRV |%s workouts |" % "".join(" %s |" % k.replace("_", " ") for k in extra),
            "|---|---|---|---|---|" + "---|" * len(extra)]
    for d in s["days"][-days:]:
        n = s["nights"].get(d)
        cell = "" if not n else hm(n["hours"]) + (" in bed" if n["measure"] == "in_bed" else "")
        if n and (n["rival"] or n.get("incomplete")):
            cell += " (unsure)"
        if d in s["naps"]:
            cell += " + nap " + hm(s["naps"][d])
        more = "".join(" %s |" % ("%.1f" % s["extra_values"][k][d] if d in s["extra_values"][k] else "") for k in extra)
        out.append("| %s | %s | %s | %s |%s %s |" % (
            d.strftime("%a %Y-%m-%d"), cell,
            "%.0f" % s["rhr_values"][d] if d in s["rhr_values"] else "",
            "%.0f" % s["hrv_values"][d] if d in s["hrv_values"] else "", more, "; ".join(by_day[d])))
    h = s["habits"]
    if h:
        out += ["", "## Habits in the last 8 weeks, to confirm", "",
                "- Training days per week, newest first: " + ", ".join(map(str, h["training_days_per_week_newest_first"])),
                *("- Weekdays, %s: %s" % (t, ", ".join("%s %d" % i for i in d.items()))
                  for t, d in h["weekdays_by_type"].items()),
                *("- Weekday of the longest %s session in each week: %s" % (
                    m["type"], ", ".join("%s %d" % i for i in m["days"].items()))
                  for m in [h["longest_session_weekday"]] if m),
                *("- Km per 7 days up to the export day, newest first, %s: %s" % (t, ", ".join(map(str, v)))
                  for t, v in h["km_per_7_days_newest_first"].items()),
                "- Typical length %d min, longest gap without a recorded workout %d days" % (h["median_minutes"], h["longest_gap_days"])]
    if s["ask_about"]:
        out += ["", "## Mornings worth asking about", ""]
        out += ["- %s: %s" % (p["date"].strftime("%a %Y-%m-%d"), p["why"]) for p in s["ask_about"]]
    return "\n".join(out) + "\n"


def as_json(s):
    def rounded(v):
        return None if v is None else round(v, 2)

    def metric(m):
        return {"latest": m["latest"], "baseline": m["baseline"], "clear_line": m["line"], "sign": m["sign"],
                "days_off_in_a_row": m["days_off_in_a_row"]}
    data = {
        "today": s["today"], "zone": s["zone"],
        "exported": s["exported"].isoformat() if s["exported_known"] else None,
        "export_age_hours": s["export_age_hours"] if s["exported_known"] else None,
        "sleep": dict(metric(s["sleep"]), measure=s["sleep"]["measure"]),
        "resting_hr": metric(s["resting_hr"]),
        "hrv": dict(metric(s["hrv"]), method=s["hrv"]["method"]),
        "breathing": metric(s["breathing"]), "wrist_temp": metric(s["wrist_temp"]),
        "sources": s["sources"], "notes": s["notes"], "habits": s["habits"], "ask_about": s["ask_about"],
        "days": [{
            "date": d,
            "sleep_hours": rounded(s["nights"][d]["hours"]) if d in s["nights"] else None,
            "sleep_measure": s["nights"][d]["measure"] if d in s["nights"] else None,
            "sleep_incomplete": bool(s["nights"].get(d, {}).get("incomplete")),
            "sleep_disputed": bool(s["nights"].get(d, {}).get("rival")),
            "nap_hours": rounded(s["naps"].get(d)),
            "resting_hr": rounded(s["rhr_values"].get(d)), "hrv_ms": rounded(s["hrv_values"].get(d)),
            "breathing": rounded(s["extra_values"]["breathing"].get(d)),
            "wrist_temp_c": rounded(s["extra_values"]["wrist_temp"].get(d)),
        } for d in s["days"]],
        "workouts": [{
            "date": w["date"], "type": w["type"], "start": local(w["t0"], w["zone"]).isoformat(),
            "end": local(w["t1"], w["zone"]).isoformat(), "minutes": rounded(w["minutes"]),
            "km": rounded(w["km"]), "avg_hr": rounded(w["avg_hr"]), "max_hr": rounded(w["max_hr"]),
        } for w in s["workouts"]],
    }

    def tidy(v):
        if isinstance(v, float):
            return round(v, 2)
        if isinstance(v, dict):
            return {str(k): tidy(x) for k, x in v.items()}
        if isinstance(v, (list, tuple)):
            return [tidy(x) for x in v]
        return v if v is None or isinstance(v, (int, str, bool)) else str(v)
    return json.dumps(tidy(data), indent=1, ensure_ascii=False) + "\n"


def parse_window(text):
    match = re.fullmatch(r"(\d{1,2})-(\d{1,2})", text)
    if not match or max(map(int, match.groups())) > 24:
        raise argparse.ArgumentTypeError("use hours such as 20-12 or 9-19")
    return tuple(int(x) % 24 for x in match.groups())


def main():
    p = argparse.ArgumentParser(description="Short daily summary from an Apple Health export.")
    p.add_argument("export", help="export.zip, the unpacked folder or the .xml file")
    p.add_argument("--out", help="folder for health-summary.md and health-summary.json")
    p.add_argument("--days", type=int, default=14, help="days in the table, up to 29 (default 14)")
    p.add_argument("--sleep-window", type=parse_window, default=(20, 12), metavar="FROM-TO",
                   help="hours in which the main sleep lies (default 20-12)")
    p.add_argument("--sleep-source", metavar="NAME", help="use only this source for sleep, such as watch or 'app 2'")
    p.add_argument("--tz", help="home time zone such as Europe/Berlin, for records without their own")
    p.add_argument("--json", action="store_true", help="print JSON instead of text")
    p.add_argument("--now", help="pretend it is this moment, such as '2026-03-02 08:00:00 +0100'")
    args = p.parse_args()
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    try:
        zone = None
        if args.tz:
            try:
                zone = ZoneInfo(args.tz)
            except Exception:
                raise ExportError("Unknown time zone: %s" % args.tz)
        now = parse_time(args.now) if args.now else datetime.now(timezone.utc)
        stream, size = open_export(args.export)
        reader = Reader(zone, now)
        with stream:
            reader.run(stream, size)
        s = summarise(reader, now, args.sleep_window, args.sleep_source)
        text, data = markdown(s, max(1, min(29, args.days))), as_json(s)
        if args.out:
            folder = os.path.expanduser(args.out)
            os.makedirs(folder, exist_ok=True)
            for name, body in (("health-summary.md", text), ("health-summary.json", data)):
                with open(os.path.join(folder, name), "w", encoding="utf-8") as f:
                    f.write(body)
            print("Saved to %s\n" % folder, file=sys.stderr)
        sys.stdout.write(data if args.json else text)
    except (ExportError, zipfile.BadZipFile, OSError, ValueError) as e:
        print("Could not make a summary: %s" % e, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
