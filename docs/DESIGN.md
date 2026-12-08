# Design — control room

Following the `frontend-design` process: plan → critique against generic defaults → build.

## Brief

Operations console for a control-room operator. Monitors a wall of CCTV feeds,
receives verified emergency incidents, and dispatches responders. Used at a desk,
in a dim room, sometimes on a wall display seen from several metres away; also
read on a responder's phone. The primary job is **notice and act in seconds**, not
browse. Secondary job: leave a defensible audit trail.

Audience: trained operators under time pressure, plus responders who only ever
see one incident at a time.

## Token system

### Colour — "dispatch console"

| Token | Hex | Job |
|---|---|---|
| ink | `#16191B` | navigation rail, primary text, primary actions |
| paper | `#F2F3F2` | page surface |
| surface | `#FBFBFA` | panels that sit on paper |
| concrete | `#D8DDDF` | hairlines, inert fills, tile borders |
| steel | `#63707A` | secondary text, idle indicators |
| signal | `#C9342B` | live stream and critical incidents **only** |
| amber | `#B37400` | warning / degraded |

Red is not decoration here: in this product red *is* the subject. Every non-emergency
surface stays neutral so a lit tally is the only thing that pulls the eye.

### Type

- **Barlow** (400/500/600) — UI and body. A signage grotesque: holds up at distance,
  stays compact in dense panels. Not Inter, not Roboto.
- **IBM Plex Mono** (400/500) — timecode, camera IDs, counters only. Monospace is
  functional here (tabular alignment of clocks and IDs), not a stylistic label.

Scale: 32/20/14/13/11. Line height 1.45 for body, 1.15 for headings. No all-caps
labels; no letter-spaced eyebrows.

### Layout

```
┌──────┬─────────────────────────────────────┬──────────────┐
│ rail │ top bar: status · clock · account   │              │
│ 76px ├─────────────────────────────────────┤  incident    │
│      │                                     │  queue       │
│ Wall │   camera wall (responsive grid)     │  344px       │
│ Alert│                                     │  fixed dock  │
│ Cams │                                     │              │
│ Admin│                                     │              │
└──────┴─────────────────────────────────────┴──────────────┘
```

Left-aligned throughout. The queue is a fixed dock, not a floating card, because
an unacknowledged incident must never be scrollable-away.

### Principles

1. **The tally square is the system's voice.** A small square lamp, not a rounded
   dot: square reads as panel hardware, dot reads as a consumer app. States: hollow
   (idle), filled signal (live), half amber (degraded), dim (offline).
2. **Structure encodes status.** Severity is a 3px left edge on the row plus a text
   label — never colour alone.
3. **No card kit.** Hairline borders and a 2px radius; no drop shadows, no gradient
   washes, no identical rounded cards for everything.
4. **One motion moment.** The tally lights once on the login screen. Everything
   else transitions only in response to an action or new data.
5. **Copy is an instruction, not a mood.** "Acknowledge", "Assign", "Escalate";
   errors say what failed and what to do.

## Critique — what I changed after checking for defaults

| Default I drifted toward | Revision |
|---|---|
| Near-black page with one bright accent (default cluster #2) | Inverted: paper-grey working surface, dark only for the rail. Reads as a desk instrument, not a dark SaaS mode. |
| Hairline rules + zero radius + dense columns = broadsheet (cluster #3) | Kept density and hairlines (correct for ops) but added the tally vocabulary and a video-first grid so it reads as instrumentation, not print. |
| Same soft grey shadow on identical cards (cluster #4) | Removed shadows entirely; hierarchy comes from panel edges and the fixed dock. |
| All-caps navigational labels | Sentence case ("Wall", "Alerts", "Cameras", "Admin"). |
| Monospace as decorative micro-label | Mono restricted to timecode, IDs and counters. |
| Big number + small label hero (default treatment) | Login hero is the tally lamp itself plus one sentence about what the product does. |

## Empty and error states

- Wall, no cameras: "No cameras configured. Cameras you add appear here."
- Queue, nothing open: "No incidents. New detections appear here."
- Login failure: "Couldn't sign in. Check the email and password."

## Implemented (milestone 1 shell)

| Route | What it does today | Honest gap |
|---|---|---|
| `/login` | Email/password sign-in, seeded accounts, one-shot tally ignition | no password reset |
| `/` | Camera wall with live previews, per-camera tally, module list, incident dock | multi-camera grid is fixed at two columns |
| `/alerts` | Incident workspace: queue, evidence snapshot, metadata, history, role-gated actions | routing policy arrives with alert delivery (milestone 5) |
| `/cameras` | Registry list, create form, enable/disable, remove (admin) | no edit form yet; API supports PATCH |
| `/admin` | Live `/health`, detector panel (checkpoint, latency, per-camera counters), capability matrix | no audit viewer or user management yet |

Implementation notes:

- `useHealth` is tri-state (`checking | up | down`). An ops console must not
  claim an outage while the first probe is still in flight.
- The incident dock hides below 900 px so the wall keeps its width on small
  screens; at ≥900 px it is fixed and never scrolls away. The Alerts workspace is
  the fallback on smaller screens.
- One typeface pair only: Barlow for UI, IBM Plex Mono for timecode, IDs and
  counters. Latin subsets only, to keep the bundle small.
- The queue polls the incident API and is never seeded with fake incidents: an
  empty state names what has to happen before an incident appears.
- Evidence snapshots are fetched as blobs with the bearer token. A bare
  `<img src>` cannot send `Authorization`, and cookies are not used.

