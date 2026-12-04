"""The deviation every run of a plant holds that has nothing to do with its fault.

A real plant's records are never clean. Besides its fault, each run has one small excursion: a
value recorded a little over its limit on some lots in a row, of a kind that does the product no
harm. The plant's log has the entry that closed it: what was put right, and that quality reviewed
the lots and found no effect.

The lot complained about is always one of those lots. It therefore breaks two limits, and only one
of them explains the complaint. An investigation has to tell the two apart. Holding every lot that
is outside a limit, or every lot that is outside one together with the lot complained about, holds
lots the fault never touched.

The two runs of lots cross: each has lots the other lacks. The excursion lies on the earlier side
as often as on the later one, and over a task set it is the shorter run nearly as often as the
longer. One thing about its shape cannot be evened out: the lot complained about tends to sit
nearer the middle of the fault's run than of this one. The README says how far that helps a guesser.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import timedelta
from typing import Callable

from ..verify import SPARE

LEAST = SPARE + 1        # sound lots the excursion always covers: one more than a solved investigation may hold for no reason
CLOSED = timedelta(minutes=20), timedelta(minutes=30)        # the log entry that closes it: how long after the last lot, and how long the job took
# A run that must hold sound lots at one end and the lot complained about inside it comes out longer than the fault's run far more
# often than shorter, and with that lot nearer its end. So where there is room for a shorter run, or for one with the lot nearer its
# middle, it is nearly always taken. The weights are for less than in the fault's run, the same, and more.
RARE_FIRST = {-1: 20, 0: 2, 1: 1}


@dataclass(frozen=True)
class Excursion:
    station: str            # the step whose record shows it
    value: str              # the value recorded over its limit
    draw: Callable          # random stream -> one recorded value
    asset: str              # the equipment the log entry is about
    entry: str              # the log entry, with {recorded} and {count}


def place(rng, lots: list[dict], kinds: list[Excursion], first: int, last: int, named: int, now, tolerated: int = 0) -> tuple[dict, tuple]:
    """Choose one kind of excursion and write it into a run of lots.

    Returns (what the answer key says of it, the log entry that closed it as (asset, words, from, to)).
    The run ends early enough for the entry to be in the log when the clock stops.
    """
    kind = rng.choice(kinds)
    after, took = CLOSED
    top = max(i for i, lot in enumerate(lots) if lot["t"][kind.station] + after + took <= now)
    start, end = run(rng, first, last, named, top, tolerated)
    hit = lots[start:end + 1]
    for lot in hit:
        lot[kind.value] = kind.draw(rng)
    low, high = min(lot[kind.value] for lot in hit), max(lot[kind.value] for lot in hit)
    noticed = hit[-1]["t"][kind.station] + after
    words = kind.entry.format(recorded=f"{low} to {high}" if low != high else f"{low}", count=len(hit))
    return {"source": kind.station, "value": kind.value, "lots": [lot["lot"] for lot in hit]}, (kind.asset, words, noticed, noticed + took)


def run(rng, first: int, last: int, named: int, top: int, tolerated: int = 0) -> tuple[int, int]:
    """Positions (start, end), both included, of the lots the excursion is on.

    first, last: the first and last lot the fault affected. named: the lot complained about, one of them.
    top: the newest lot the excursion may reach. tolerated: lots just before `first` that it is tolerable to hold.
    """
    ways = []
    for sound in range(LEAST, LEAST + 3):
        if first - tolerated - sound >= 0:                    # on the earlier side: it starts with sound lots and ends before the fault's last lot
            ways += [(first - tolerated - sound, end) for end in range(named, last)]
        if last + sound <= top:                               # on the later side: it starts after the fault's first lot and ends with sound lots
            ways += [(start, last + sound) for start in range(first + 1, named + 1)]
    if not ways:                                              # no room to cross: the newest lots have no record yet, and the lot named is the fault's last
        ways = [(first - tolerated - LEAST, named)]
    earlier = rng.choice(sorted({start < first for start, _ in ways}))
    ways = [w for w in ways if (w[0] < first) == earlier]
    sign = lambda x: (x > 0) - (x < 0)
    off_centre = lambda start, end: abs(start + end - 2 * named)
    # How a run compares with the fault's: (its length, how far the lot named is from its middle), each as less, the same or more.
    shape = lambda w: (sign((w[1] - w[0]) - (last - first)), sign(off_centre(*w) - off_centre(first, last)))
    shapes = sorted({shape(w) for w in ways})
    chosen = rng.choices(shapes, weights=[RARE_FIRST[length] * RARE_FIRST[centre] for length, centre in shapes])[0]
    return rng.choice([w for w in ways if shape(w) == chosen])
