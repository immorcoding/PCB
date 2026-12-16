# Inbox: tools/258-windows

## Signals (routing)

- 2026-12-16, issue 258: the coordinator decided that a best-effort small supply tried again in a window may start thin from its via when 0.2 does not fit there (0.2 all the way is tried first; must lines keep their rule); only the length at 0.2 and above counts, the thin stretch is listed per line, and a line a window lays may not get a longer thin stretch unless its own 0.2 length grows. On the R3 replay four of these thin starts were refused by the keep rule for a 0.064-0.071 mm short piece in the geometry step (K348).
