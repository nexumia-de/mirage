---
type: Concept
title: NMEA logs
description: What Mirage reads of an imported NMEA log (a recording of a real drive) - GGA and RMC sentences with a fix, merged per second, at the recorded times - how it finds the date and crosses midnight, and what it skips.
tags: [nmea, tracks, import]
generated: { by: claude-code/2.1.336, at: 2026-12-07T12:00:00Z }
sources:
  - id: gpsd
    resource: https://gpsd.gitlab.io/gpsd/NMEA.html
    title: gpsd, "NMEA Revealed" (GGA and RMC field layouts), read 2026-12-07
---

# NMEA logs

Issue #21: a recording of a real drive (`.nmea`, often also `.log` or
`.txt`) plays back as it was driven. The Tracks page (**Import Track
File…**) and `mirage --play drive.nmea` take it; `mirage/track_files.py`
tells it from GPX by its content (GPX starts with `<`), so the file name
does not matter. `mirage/nmea_log.py` reads it without GTK.

## What is read

- **GGA and RMC only**, from any talker (`GP`, `GN`, `GL`, `GA`,
  `GB`/`BD`). Other sentences (GSA, GSV, VTG, …) are skipped. A sentence
  may start anywhere in a line, because many loggers write a time stamp
  first. A sentence with a wrong `*` checksum is skipped. One without a
  checksum is read only in a log that has none at all; in a log with
  checksums it is a line cut off (a logger that lost power) and skipped.
  Numbers must be plain digits, so a garbled field such as `52nan` is
  no position.
- **Only fixes**: GGA with quality 1 or more, RMC with status `A`, and a
  valid latitude, longitude and time (no minutes of 60 or more, no
  latitude above 90°, no longitude above 180°). Field layouts after
  gpsd's reference[^gpsd].
- **One point per recorded second**: GGA and RMC of the same time
  follow each other and become one point; the position is the first one
  read, the altitude comes from GGA (metres above sea level), the date
  from RMC.
- **The times as recorded**: a fix with an RMC date is at that date. A
  fix without one is put within 12 hours of the fix before it, so
  midnight in a log without RMC moves on to the next day; fixes before
  the first RMC count back from it the same way (23:59:58 before an RMC
  at 00:00:00 is the day before). A log of GGA only starts on
  1 January 2000.
- **Wrong times**: a second that repeats or goes back is skipped. A
  single fix whose time is later than the next two fixes (a corrupt
  time or date that passed the checksum) is skipped instead, so it
  neither drops the rest of the drive nor adds a pause of hours.
- A log needs two such points; else the import says "The file has no
  NMEA positions with a fix".

## What becomes of it

One timed track named after the file, stored like any other as GPX in
the tracks library (`mirage/tracks.py`), with the HDOP of each GGA and
the signal losses ([recorded signal](recorded-signal.md)), so it plays in
**Real Time** (and ×2 … ×10) or at a set speed, with seek, loop and the
realism options. Speed and heading come from the recorded positions and
times, the same way as for a timed GPX track.

Not taken over: the speed and course of the sentences (playback
derives them, as above).

## Signal loss

The stretch between two fixes is a signal loss (issue #44) when

- the receiver said so in between (GGA with quality 0 or none, RMC with
  status `V`, with or without a time) and the stretch is longer than 1.5
  usual intervals of the log. Some receivers send status `V` beside a
  valid GGA: a no-fix sentence with the time of one of the two fixes does
  not count, and the 1.5 intervals cover one without a time; or
- the log is silent for more than 10 s and more than 5 usual intervals:
  some receivers send nothing without a fix. Shorter silences are lost
  lines, and a logger that writes every 10 s is not one long tunnel.

The usual interval is the median of the times between two fixes without
a "no fix" in between, or 1 s if there are none, so a log that is mostly
losses keeps them. The limits are Mirage's own choice, not measured on real logs. Seconds
without a fix before the first and after the last fix are no part of the
track.

[^gpsd]: [gpsd, NMEA Revealed](https://gpsd.gitlab.io/gpsd/NMEA.html)
