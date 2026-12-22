---
type: Concept
title: Recorded signal
description: How the signal loss and the accuracy of a recorded drive are kept (GPX track segments and HDOP) and played back, what counts as a signal loss, and the preference that turns it off.
tags: [tracks, gpx, nmea, playback, accuracy]
resource: ../mirage/playback.py
generated: { by: claude-code/2.1.356, at: 2026-12-22T22:25:00Z }
sources:
  - id: gpx
    resource: https://www.topografix.com/GPX/1/1/
    title: GPX 1.1 schema documentation (trksegType, wptType); the trkseg sentence as quoted in issue #44; the site is blocked in the cloud container
---

Issue #44: a recorded drive plays back with the signal the receiver had.

# What a track keeps

Two fields of `gpx.Point`, read and written by `mirage/gpx.py`, so they
survive saving, deleting and Undo:

- **`after_loss`**: the recording had no signal between the point before
  and this one. In the file this is a new `trkseg`, which GPX defines for
  a receiver that lost its fix[^gpx]. Empty segments count for nothing.
- **`hdop`**: the point's `<hdop>`; zero, negative and unreadable values
  count as none.

An [NMEA log](nmea-logs.md#signal-loss) gets both from its sentences.

Tracks saved before this change are one segment without HDOP: they open
and play as before. The loss is not in those files, so a drive has to be
imported again to get it.

# How it plays

- **Signal loss**: between its two fixes Mirage sends nothing, like the
  Signal Loss preference: GeoClue keeps the last position, gpsd clients
  get "no fix" ([gpsd emulation](gpsd.md)); for longer losses see
  [the real position](#the-real-position-in-between). In real time that lasts as
  long as recorded, at a set speed as long as the straight line between
  the two fixes takes. Those two fixes are sent, with the speed and
  heading of the drive beside the loss, not of the jump across it.
- **Accuracy**: the HDOP of the last recorded fix passed, as the step
  GeoClue makes of it (`nmea.accuracy`), at best 1 m: up to HDOP 1
  GeoClue reports 0 m, which Mirage never offers
  ([GeoClue](geoclue.md)). So apps get 1, 3, 50, 100 or 300 m, and an
  HDOP of 0.9 goes out as 2.0. A point without HDOP gets the accuracy
  of the Preferences.
- An app that connects during a loss gets nothing until the signal is
  back (`Feeder`), not the position the track started at.

The status line says "Signal lost (as recorded)". The line on the map
still crosses the gap.

# The real position in between

GeoClue ignores its other sources only for 30 s after a fix better than
20 m ([how it chooses](geoclue.md#how-geoclue-chooses-between-mirage-and-the-real-gps)).
So in a loss longer than that, and in a stretch recorded with an HDOP
above 5 (50 m and more), apps can get the phone's real Wi-Fi, cell or IP
position. The Signal Loss preference and an accuracy of 50 m or more have
always done the same. It is what GeoClue does with a real receiver in a
tunnel too, so Mirage plays it that way and the description of the Tracks
preferences says so; **Only the Simulated Position** in Host Setup
prevents it. From GeoClue's source, not tried on the phone.

# The preference

Preferences → Tracks → **Recorded Signal**, on by default. Off, a
recording plays in a straight line across its gaps and with the chosen
accuracy, as before. It is there because the Accuracy preference would
otherwise do nothing for a recording with HDOP, and because some
programs also start a new `trkseg` where the user paused the recording:
in real time such a pause is a signal loss as long as the pause. Like
the other options of the group it applies from the next Play.

# Not tested

With a log of a real receiver in a real tunnel, and what navigation apps
on the phone do during the loss. The tests use written logs.

[^gpx]: [GPX 1.1](https://www.topografix.com/GPX/1/1/)
