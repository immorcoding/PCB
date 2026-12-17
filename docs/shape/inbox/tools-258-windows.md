# Inbox: tools/258-windows

## Signals (routing)

- 2026-12-16, issue 258: the coordinator decided that a best-effort small supply tried again in a window may start thin from its via when 0.2 does not fit there (0.2 all the way is tried first; must lines keep their rule); only the length at 0.2 and above counts, the thin stretch is listed per line, and a line a window lays may not get a longer thin stretch unless its own 0.2 length grows. On the R3 replay four of these thin starts were refused by the keep rule for a 0.064-0.071 mm short piece in the geometry step (K348).
- 2026-12-16, issue 258: the coordinator chose how far a released line may get worse for the field's share: its stretch below 0.12 may grow 1 mm per window and 1 mm in all unless its own 0.2 grows as much; a window's 0.2 gain must exceed the thin growth of all lines; released lines carry a length cost in the window model so that they take no detours. The share alone moves with the total length, so results are reported in absolute mm too.
