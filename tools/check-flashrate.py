"""WCAG 2.3.1 guard for the sky storm.

Every storm layer flashes ONCE per cycle, at the start of its cycle (delay + k*PERIOD).
All layers share ONE period, so their phase relationships are fixed and the worst-case
cluster is exactly what these delays set — it can never drift into a pile-up (distinct
periods eventually align everything; a shared period cannot).

This computes every flash onset across a few cycles (so clusters that straddle the loop
boundary are caught too) and reports the maximum number of flashes in any 1-second
sliding window. WCAG 2.3.1 allows at most THREE; we want a margin. Simultaneous onsets
(within 30 ms) read as one brighter flash and are merged.

Two rules are checked:
  1. worst-case flashes/second  <= 3
  2. the LARGE-AREA flashes (the sheet + the two cloud booms — the ones that light a
     big patch of sky) are never within 1 s of one another.

Keep this table in exact sync with the animation-delay values in Assets/css/flash.css.
"""

PERIOD = 9
CYCLES = 3          # scan enough cycles that loop-boundary clusters are counted
MERGE = 0.030
WINDOW = 1.0
LIMIT = 3

# (name, delay_seconds, is_large_area)
LAYERS = [
    ("bolt-a", 0.0, False),
    ("bolt-b", 0.6, False),   # pair with a -> a believable double strike
    ("sheet",  1.5, True),    # broad, whole-sky, gentle
    ("bolt-c", 2.6, False),
    ("bolt-d", 3.4, False),
    ("boom-L", 4.5, True),    # a thunderhead lighting the LEFT cloud from within
    ("bolt-e", 5.8, False),
    ("bolt-f", 6.4, False),   # pair with e
    ("boom-R", 7.5, True),    # the RIGHT cloud
]


def main():
    onsets = []
    for name, d, large in LAYERS:
        k = 0
        while d + k * PERIOD < CYCLES * PERIOD:
            onsets.append((round(d + k * PERIOD, 6), name, large))
            k += 1
    onsets.sort()

    merged = []
    for t, name, large in onsets:
        if merged and t - merged[-1][0] <= MERGE:
            merged[-1] = (merged[-1][0], merged[-1][1] + [name], merged[-1][2] or large)
        else:
            merged.append((t, [name], large))
    times = [m[0] for m in merged]

    worst, worst_at, j = 0, None, 0
    for i in range(len(times)):
        while times[i] - times[j] >= WINDOW:
            j += 1
        if i - j + 1 > worst:
            worst = i - j + 1
            worst_at = (times[j], times[i])

    large_times = sorted(t for t, names, large in merged if large)
    min_large_gap = min((b - a for a, b in zip(large_times, large_times[1:])), default=999)

    n_per_cycle = len(LAYERS)
    cadence = PERIOD / n_per_cycle

    print(f"shared period: {PERIOD}s, {n_per_cycle} layers -> a strike every {cadence:.2f}s")
    print(f"large-area (sheet + booms) flashes: min gap {min_large_gap:.2f}s "
          f"({'OK' if min_large_gap > WINDOW else 'TOO CLOSE'})")
    print(f"WORST 1-second window: {worst} flashes"
          + (f"  (t={worst_at[0]:.2f}..{worst_at[1]:.2f}s)" if worst_at else ""))
    ok = worst <= LIMIT and min_large_gap > WINDOW
    print(f"WCAG 2.3.1 (<= {LIMIT} flashes/sec): {'PASS' if ok else 'FAIL'}")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
