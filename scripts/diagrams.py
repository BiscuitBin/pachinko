"""Draw and check the SVG diagrams embedded in the handbook.

Run it through `just diagrams` to redraw, or with `--check` (run by `just
check-docs` and the `diagrams` pre-commit hook) to verify every SVG under
`docs/` matches this script byte for byte without writing anything. The script
owns each diagram's layout and words: edit it and rerun `just diagrams`, never
the SVG. Standard library only. Every SVG carries its own light and dark
colours, chosen by `prefers-color-scheme`, and an opaque background, so it
stays legible when the page's theme and the reader's system theme differ.

Decision diagrams illustrate rules from docs/specs/pachinko.allium. The tick
diagrams illustrate the implementation observations in docs/explanation/tick-order.md.
"""

import math
import os
import stat
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DOCS = ROOT / "docs"
DECISION_0020 = DOCS / "decisions" / "0020"
TICK_ORDER = DOCS / "explanation" / "tick-order"

LIGHT = {
    "bg": "#ffffff", "fg": "#1f2328", "muted": "#59636e", "line": "#d1d9e0",
    "box": "#f6f8fa", "info": "#ddf4ff", "ok": "#dafbe1", "warn": "#fff8c5",
    "bad": "#ffebe9", "accent": "#0969da",
}
DARK = {
    "bg": "#0d1117", "fg": "#e6edf3", "muted": "#9198a1", "line": "#3d444d",
    "box": "#151b23", "info": "#0c2d6b", "ok": "#0f3d1d", "warn": "#3b2e00",
    "bad": "#5d0f12", "accent": "#4493f8",
}
FONT = "-apple-system, BlinkMacSystemFont, 'Segoe UI', 'Noto Sans', Helvetica, Arial, sans-serif"


def esc(s):
    return str(s).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace('"', "&quot;")


def style():
    def tokens(palette):
        return " ".join(f"--{k}: {v};" for k, v in palette.items())

    return "\n".join([
        "<style>",
        f"svg {{ {tokens(LIGHT)} }}",
        f"@media (prefers-color-scheme: dark) {{ svg {{ {tokens(DARK)} }} }}",
        f"text {{ font-family: {FONT}; fill: var(--fg); }}",
        "text.muted { fill: var(--muted); }",
        ".bg { fill: var(--bg); }",
        ".lane { stroke: var(--line); stroke-width: 1; }",
        ".edge { fill: none; stroke: var(--fg); stroke-width: 1.4; }",
        ".edge.accent { stroke: var(--accent); }",
        ".edge.dash { stroke-dasharray: 5 4; }",
        ".head { fill: var(--fg); }",
        ".head.accent { fill: var(--accent); }",
        ".frame { fill: none; stroke: var(--fg); stroke-width: 1.4; }",
        ".box { stroke: var(--line); stroke-width: 1.2; }",
        ".box.dash { stroke-dasharray: 5 4; }",
        ".box.plain { fill: var(--box); } .box.info { fill: var(--info); } .box.ok { fill: var(--ok); }",
        ".box.warn { fill: var(--warn); } .box.bad { fill: var(--bad); } .box.none { fill: var(--bg); }",
        "</style>",
    ])


def text(x, y, s, size=13, muted=False, anchor="start", bold=False, middle=False):
    lines = str(s).split("\n")
    step = size * 1.3
    y0 = y - (len(lines) - 1) * step / 2 if middle else y
    attrs = f'x="{x:g}" y="{y0:g}" font-size="{size:g}" text-anchor="{anchor}" dominant-baseline="middle"'
    if muted:
        attrs += ' class="muted"'
    if bold:
        attrs += ' font-weight="600"'
    spans = "".join(
        f'<tspan x="{x:g}" dy="{step if i else 0:g}">{esc(line)}</tspan>' for i, line in enumerate(lines)
    )
    return f"<text {attrs}>{spans}</text>"


def box(x, y, w, h, label="", fill="plain", size=13, bold=False, dash=False):
    cls = f"box {fill}" + (" dash" if dash else "")
    out = f'<rect x="{x:g}" y="{y:g}" width="{w:g}" height="{h:g}" rx="6" class="{cls}"/>'
    if label:
        out += "\n" + text(x + w / 2, y + h / 2, label, size=size, anchor="middle", bold=bold, middle=True)
    return out


def arrow(points, accent=False, dash=False):
    path = " ".join(("L" if i else "M") + f"{x:g} {y:g}" for i, (x, y) in enumerate(points))
    (x1, y1), (x2, y2) = points[-2], points[-1]
    a = math.atan2(y2 - y1, x2 - x1)
    length, half = 8, 4.5
    p1 = (x2 - length * math.cos(a) + half * math.sin(a), y2 - length * math.sin(a) - half * math.cos(a))
    p2 = (x2 - length * math.cos(a) - half * math.sin(a), y2 - length * math.sin(a) + half * math.cos(a))
    cls = "edge" + (" accent" if accent else "") + (" dash" if dash else "")
    head = "head" + (" accent" if accent else "")
    return (
        f'<path d="{path}" class="{cls}"/>\n'
        f'<polygon points="{x2:g},{y2:g} {p1[0]:.1f},{p1[1]:.1f} {p2[0]:.1f},{p2[1]:.1f}" class="{head}"/>'
    )


def lanes(names, top, right):
    out = []
    for name, y in names:
        out.append(text(10, top + y, name, size=12, muted=True))
        out.append(f'<line x1="130" y1="{top + y:g}" x2="{right:g}" y2="{top + y:g}" class="lane"/>')
    return out


def svg(width, height, title, desc, body):
    return "\n".join([
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" width="{width}" height="{height}"'
        ' role="img" aria-labelledby="title desc">',
        f'<title id="title">{esc(title)}</title>',
        f'<desc id="desc">{esc(desc)}</desc>',
        style(),
        f'<rect width="{width}" height="{height}" rx="8" class="bg"/>',
        *body,
        "</svg>",
        "",
    ])


def defect():
    """Diagram A: open questions 10 and 9, under the rules before decision 0020."""
    b = [text(130, 14, "Open question 10: one version shed twice", bold=True)]
    b += lanes([("publisher", 40), ("consumer c1", 84), ("record k", 128), ("superseded queue", 176),
                ("dead letters", 220)], 0, 750)
    b.append(arrow([(200, 90), (200, 118)]))
    b.append(text(208, 104, "pull", size=12))
    b.append(box(154, 141, 100, 24, "rank 1, held", fill="info", size=12))
    b.append(arrow([(360, 46), (360, 118)]))
    b.append(text(368, 58, "publish rank 2", size=12))
    b.append(box(318, 141, 84, 24, "rank 2", size=12))
    b.append(arrow([(402, 155), (440, 170)], accent=True))
    b.append(box(440, 164, 64, 24, "rank 1", fill="bad", size=12))
    b.append(text(330, 199, "Supersede sheds the version c1 holds", size=11, muted=True))
    b.append(arrow([(580, 90), (580, 118)]))
    b.append(text(588, 104, "nack k", size=12))
    b.append(arrow([(580, 132), (580, 208)], accent=True))
    b.append(box(548, 208, 64, 24, "rank 1", fill="bad", size=12))
    b.append(text(590, 199, "nack dead-letters it too", size=11, muted=True))
    b.append(text(130, 254, "Rank 1 ends in both shed queues.", size=12, bold=True))

    top = 280
    b.append(text(130, top + 14, "Open question 9: one lease handed k twice", bold=True))
    b += lanes([("publisher", 40), ("consumer c1", 84), ("record k", 128)], top, 750)
    b.append(arrow([(190, top + 90), (190, top + 118)]))
    b.append(text(198, top + 104, "pull, lease L", size=12))
    b.append(box(144, top + 141, 100, 24, "rank 1, held", fill="info", size=12))
    b.append(arrow([(320, top + 90), (320, top + 118)]))
    b.append(text(328, top + 104, "ack k", size=12))
    b.append(box(280, top + 141, 80, 24, "removed", fill="none", size=12, dash=True))
    b.append(arrow([(450, top + 46), (450, top + 118)]))
    b.append(text(458, top + 58, "publish rank 2", size=12))
    b.append(box(394, top + 141, 112, 24, "rank 2, queued", size=12))
    b.append(arrow([(620, top + 90), (620, top + 118)]))
    b.append(text(628, top + 104, "pull, lease L", size=12))
    b.append(box(570, top + 141, 100, 24, "rank 2, held", fill="bad", size=12))
    b.append(text(130, top + 190, "Lease L is handed k a second time.", size=12, bold=True))
    return svg(
        760, top + 210,
        "The defect before decision 0020",
        "Two timelines under the rules before decision 0020. Open question 10: consumer c1 pulls k at "
        "rank 1; a publish of rank 2 makes Supersede shed rank 1, which c1 still holds, into the superseded "
        "queue; c1's nack then makes rank 1 a dead letter too. Open question 9: under lease L, c1 pulls k at "
        "rank 1 and acks it, which removes the record; a publish of rank 2 creates a new, queued record; "
        "c1 pulls again under L and is handed k a second time.",
        b,
    )


def held_record():
    """Diagram B: a held record's life under decision 0020."""
    b = [box(20, 120, 90, 40, "queued", bold=True)]
    b.append('<rect x="170" y="50" width="310" height="190" rx="10" class="frame"/>')
    b.append(text(184, 68, "held, under one lease", bold=True))
    b.append(box(190, 122, 96, 36, "unsettled", fill="info"))
    b.append(box(366, 84, 90, 36, "acked", fill="ok"))
    b.append(box(366, 160, 90, 36, "nacked", fill="bad"))
    b.append(arrow([(286, 132), (366, 104)]))
    b.append(text(316, 108, "ack", size=12))
    b.append(arrow([(286, 148), (366, 176)]))
    b.append(text(312, 174, "nack", size=12))
    b.append(text(184, 214, "The first mark stands: a repeat only extends\nthe lease, the other is refused (MarkConflict).",
                  size=11, muted=True))
    b.append(arrow([(110, 140), (190, 140)]))
    b.append(text(130, 128, "pull", size=12))
    b.append(arrow([(325, 22), (325, 50)], accent=True, dash=True))
    waits = (
        "A publish above the stored rank waits behind the held version, and a\n"
        "still higher one replaces only the waiting one. Nothing held changes."
    )
    b.append(text(335, 16, waits, size=11, muted=True))
    b.append(box(560, 120, 110, 40, "lease end", fill="warn", bold=True))
    b.append(arrow([(480, 140), (560, 140)]))
    b.append(text(492, 126, "release", size=12))
    b.append(text(492, 156, "or lapse", size=12))
    b.append(box(712, 120, 84, 40, "removed", fill="none", dash=True))
    b.append(arrow([(670, 140), (712, 140)]))
    b.append(text(678, 96, "acked or nacked,\nnothing deferred", size=11, muted=True))
    b.append(arrow([(615, 160), (615, 280), (65, 280), (65, 160)]))
    b.append(text(340, 268, "unsettled, or a newer version deferred: queued again", size=12, anchor="middle"))
    return svg(
        810, 296,
        "A held record's life under decision 0020",
        "A record is queued until a pull under a lease makes it held. While held it is unsettled until an "
        "ack marks it acked or a nack marks it nacked; the first mark stands, a repeat only extends the "
        "lease, and the other mark is refused with MarkConflict. A publish above the stored rank waits "
        "behind the held version, and a still higher one replaces only the waiting version; nothing held "
        "changes. The lease ends by release or by lapse: a record that is unsettled, or has a newer version "
        "deferred behind it, is queued again; an acked or nacked record with nothing deferred is removed.",
        b,
    )


LEASE_END = [
    (
        "unsettled",
        ("held version → nowhere", "record → queued, same position", "RequeueUnsettledRecord", "info"),
        (
            "held version → superseded queue",
            "newer version → queued at\nthe held version's position",
            "SupersedeUnsettledHeldVersion",
            "warn",
        ),
    ),
    (
        "acked",
        ("held version → nowhere: consumed", "record → removed", "ConsumeAckedRecord", "ok"),
        (
            "held version → nowhere: consumed",
            "newer version → queued at\nits arrival position",
            "ConsumeAckedVersionQueueDeferred",
            "ok",
        ),
    ),
    (
        "nacked",
        ("held version → dead letters", "record → removed", "DeadLetterNackedRecord", "bad"),
        (
            "held version → dead letters",
            "newer version → queued at\nits arrival position",
            "DeadLetterNackedVersionQueueDeferred",
            "bad",
        ),
    ),
]


def lease_end():
    """Diagram E: the six rows of the specification's "Lease end" table."""
    x0, w, h, y0 = 110, 300, 92, 56
    b = [text(10, 14, "When a lease ends, by release or by lapse, each held record:", bold=True)]
    b.append(text(10, 40, "mark", size=12, muted=True))
    b.append(text(x0 + w / 2, 40, "nothing deferred", anchor="middle", bold=True))
    b.append(text(x0 + w * 1.5 + 10, 40, "a newer version deferred", anchor="middle", bold=True))
    for r, (mark, *cells) in enumerate(LEASE_END):
        y = y0 + r * (h + 8)
        b.append(text(10, y + h / 2, mark, bold=True))
        for c, (held, record, rule, fill) in enumerate(cells):
            x = x0 + c * (w + 10)
            b.append(f'<rect x="{x:g}" y="{y:g}" width="{w:g}" height="{h:g}" rx="6" class="box {fill}"/>')
            b.append(text(x + 10, y + 16, held, size=12, bold=True))
            b.append(text(x + 10, y + 36, record, size=12))
            b.append(text(x + 10, y + h - 12, rule, size=10.5, muted=True))
    rows = "; ".join(
        f"{mark} with {deferred}: {held}, {record.replace(chr(10), ' ')} ({rule})"
        for mark, *cells in LEASE_END
        for deferred, (held, record, rule, _) in zip(("nothing deferred", "a newer version deferred"), cells)
    )
    return svg(
        730, y0 + 3 * (h + 8) + 4,
        "The six outcomes when a lease ends",
        "When a lease ends, by release or by lapse, each held record goes by its mark and by whether a "
        f"newer version is deferred behind it. {rows}.",
        b,
    )


def positions():
    """Diagram C: where a key's newer version is queued when the lease ends."""
    cols = {11: 230, 12: 330, 13: 410, 14: 490}
    cw, row_h, y0 = 70, 52, 44
    b = [text(10, 30, "position", size=12, muted=True)]
    for p, x in cols.items():
        b.append(text(x + (45 if p == 11 else cw / 2), 30, str(p), size=12, muted=True, anchor="middle"))
    b12 = (12, "b", "plain", cw, False)
    c13 = (13, "c", "plain", cw, False)
    rows = [
        (
            "while the lease holds k r1",
            "",
            [(11, "k r1, held", "info", 90, False), b12, c13, (14, "k r2 deferred", "none", cw + 30, True)],
        ),
        ("lease end, k r1 unsettled", "k r1 → superseded queue", [(11, "k r2", "warn", 90, False), b12, c13]),
        ("lease end, k r1 acked or nacked", "k r1 consumed, or a dead letter", [b12, c13, (14, "k r2", "warn", cw, False)]),
    ]
    for r, (label, note, cells) in enumerate(rows):
        y = y0 + r * row_h
        b.append(text(10, y + 15, label, size=12, bold=True))
        if note:
            b.append(text(10, y + 33, note, size=11, muted=True))
        for p, cell, fill, w, dash in cells:
            b.append(box(cols[p], y, w, 30, cell, fill=fill, size=12, dash=dash))
    b.append(text(10, y0 + 3 * row_h + 8, "k r2 arrived after c, so it was given arrival position 14.",
                  size=11, muted=True))
    return svg(
        610, y0 + 3 * row_h + 22,
        "Where a key's newer version is queued when the lease ends",
        "A pocket's records by position. The lease holds k at rank 1 at position 11; b and c are queued at "
        "12 and 13; k at rank 2 then arrives, is deferred and is given arrival position 14. If k rank 1 is "
        "unsettled when the lease ends, it goes to the superseded queue and k rank 2 is queued at 11, its "
        "place. If k rank 1 was acked or nacked, it is consumed or becomes a dead letter, and k rank 2 is "
        "queued at 14, where it arrived, behind b and c.",
        b,
    )


def tick_flow(title, description, steps):
    width, height = 760, 136
    body = [text(16, 22, title, size=15, bold=True)]
    for i, (label, fill) in enumerate(steps):
        x = 16 + i * 188
        if i:
            body.append(arrow([(x - 16, 81), (x, 81)]))
        body.append(box(x, 45, 164, 72, label, fill=fill, size=12))
    return svg(width, height, title, description, body)


def tick_timeline(title, description, columns, rows):
    """Lay ordered events out in columns of equal width, with one row per case."""
    width = 760
    label_width = 116
    column_width = (width - label_width - 16) / len(columns)
    card_height = 60
    row_stride = card_height + 12
    body = [text(16, 22, title, size=15, bold=True)]
    for i, label in enumerate(columns):
        x = label_width + i * column_width
        body.append(text(x + column_width / 2, 49, label, size=12, muted=True, anchor="middle"))
    for j, (row_label, fill, cells) in enumerate(rows):
        y = 66 + j * row_stride
        body.append(text(16, y + card_height / 2, row_label, size=12, bold=True, middle=True))
        for i, cell in enumerate(cells):
            x = label_width + i * column_width
            body.append(box(x + 4, y, column_width - 8, card_height, cell, fill=fill, size=12))
    return svg(width, 66 + len(rows) * row_stride, title, description, body)


TICK_FLOWS = {
    "python-tick.svg": (
        "One Python tick",
        "Read one effective time max(now, latest) and commit TickMovesTimeOn. Check and commit "
        "each due lapse by expiry then grant order, then each due superseded record by expiry "
        "then creation order, then each due dead letter by expiry then creation order.",
        [
            ("Read effective time\nmax(now, latest);\nTickMovesTimeOn", "info"),
            ("Check and commit\ndue lapses\nExpiry, then grant", "ok"),
            ("Check and commit\ndue superseded records\nExpiry, then creation", "warn"),
            ("Check and commit\ndue dead letters\nExpiry, then creation", "bad"),
        ],
    ),
    "rust-tick.svg": (
        "One Rust tick",
        "Read one effective time max(now, latest) and advance latest (TickMovesTimeOn). Lapse "
        "the due prefix by expiry then grant order. Remove due superseded prefix then due "
        "dead-letter prefix, each by expiry then arrival.",
        [
            ("Read effective time\nmax(now, latest);\nTickMovesTimeOn", "info"),
            ("Lapse the due prefix\nExpiry, then grant", "ok"),
            ("Remove due\nsuperseded prefix\nExpiry, then arrival", "warn"),
            ("Remove due\ndead-letter prefix\nExpiry, then arrival", "bad"),
        ],
    ),
}

TICK_TIMELINES = {
    "distinct-expiries.svg": (
        "Different lease deadlines",
        "Pull A at 0 and B at 1, renew A at 2, then tick at 12. "
        "Both implementations lapse B due at 11 before A due at 12.",
        ("Time 0", "Time 1", "Time 2", "Tick at 12"),
        [
            ("Both", "info", ("Pull A\nDue at 10", "Pull B\nDue at 11",
                              "Renew A\nDue at 12", "Lapse B, then A")),
        ],
    ),
    "tied-expiries.svg": (
        "Equal deadlines after reclaim and renewal",
        "Pull A at 0 and B at 1. At 10 lapse and reclaim A, then renew A before B. "
        "At 20 both Python and Rust lapse B then A in grant order, even when Rust "
        "is given scripted ids 20 for B and 10 for A.",
        ("Times 0 and 1", "Tick and pull at 10", "Renewals at 10", "Tick at 20"),
        [
            (
                "Both\n(ascending ids)", "info",
                (
                    "Pull A, then B", "Lapse original A\nand reclaim it",
                    "Renew A, then B\nBoth due at 20", "Lapse B, then A",
                ),
            ),
            (
                "Rust with\nscripted ids", "ok",
                (
                    "Pull A, then B (20)", "Reclaim A (10)",
                    "Renew A, then B\nBoth due at 20", "Lapse B, then A",
                ),
            ),
        ],
    ),
    "paired-shed.svg": (
        "Two lapses add to both shed queues",
        "At 0 prepare two records per pocket, defer a newer s and nack d. Tick at 10 in "
        "grant order A then B to give both lists A then B. Reversing the due set gives both "
        "lists B then A. The four entries are due at 30. Both implementations report no lapsed "
        "leases and two counts of two.",
        ("Prepare at 0", "Lapse at 10", "Both lists after 10", "All due at 30"),
        [
            (
                "Ordinary order", "info",
                (
                    "Defer a newer s\nand nack d", "A, then B", "A, then B",
                    "Both count\n2 and 2",
                ),
            ),
            ("Reversed control", "ok", ("Same setup", "B, then A", "B, then A", "Same deadlines")),
        ],
    ),
    "zero-ttl.svg": (
        "Zero TTLs drain in one tick",
        "Before the deadline a newer s is deferred and d is nacked. At the deadline "
        "the lapse queues the newer s and creates both shed entries with zero TTL. "
        "Both decay in that same tick.",
        ("Before the deadline", "Lapse at the deadline", "Decay at the same time"),
        [
            (
                "Both", "info",
                (
                    "Newer s deferred\nd nacked\nShed queues empty",
                    "Newer s queued\nOne entry per shed queue\nBoth TTLs zero",
                    "Both entries decay\nNewer s stays queued",
                ),
            ),
        ],
    ),
    "backward-clock.svg": (
        "Shed entries after a backward clock step",
        "Release A at 30, then release B with the clock set to 20. Both implementations hold "
        "effective time at 30, so both entries in each queue are stamped 30 and due at 50; "
        "tick at 40 is empty and tick at 50 removes two per category.",
        ("Release A at 30", "Release B at raw 20", "Tick at 40", "Tick at 50"),
        [
            (
                "Both", "info",
                ("A due at 50", "A50 then B50\nin both lists", "Empty\n(due at 50)", "Two per category"),
            ),
        ],
    ),
    "cross-queue.svg": (
        "Category priority can run against deadlines",
        "At 53 Python removes the superseded entry due at 53 then the dead letters "
        "due at 13 in order y then a. At 52 Rust removes the superseded entries due "
        "at 51 and 52 before the dead letters due at 11 and 12.",
        ("Tick", "Superseded first", "Then dead letters"),
        [
            ("Python", "info", ("Tick at 53", "s due at 53", "y, then a\nBoth due at 13")),
            ("Rust", "ok", ("Tick at 52", "A due at 51\nB due at 52", "A due at 11\nB due at 12")),
        ],
    ),
    "partial-tick.svg": (
        "Backward clock holds at 20; partial stops only on corrupted state",
        "With the clock backward at renewal and tick 15, both Python and Rust hold time at 20: "
        "both lapse A at 20, decay the stale entry, renew B to 30, and lapse and decay B at 30. "
        "On a hand-built corrupted state where B is leased at max_consecutive_expiries, Python "
        "commits TickMovesTimeOn and A before rejecting B on ExpiriesWithinLimit.",
        ("Before tick", "Tick at raw 15", "State after tick", "At tick 30"),
        [
            (
                "Both\n(backward clock)", "ok",
                (
                    "A and stale due\nB due at 30",
                    "A lapsed at 20\nOne superseded decay",
                    "A queued, B leased",
                    "B lapsed at 30\nOne dead-letter decay",
                ),
            ),
            (
                "Python on\ncorrupted state", "warn",
                (
                    "A due, B at cap\nStale entry due",
                    "TickMovesTimeOn, A\nreject B before decay",
                    "A queued, B leased\nStale entry remains",
                    "—",
                ),
            ),
        ],
    ),
}


DECISION_DIAGRAMS = {
    "defect.svg": defect,
    "held-record.svg": held_record,
    "lease-end.svg": lease_end,
    "positions.svg": positions,
}


def diagrams():
    for name, draw in DECISION_DIAGRAMS.items():
        yield DECISION_0020 / name, draw()
    for name, flow in TICK_FLOWS.items():
        yield TICK_ORDER / name, tick_flow(*flow)
    for name, timeline in TICK_TIMELINES.items():
        yield TICK_ORDER / name, tick_timeline(*timeline)


def render_diagrams():
    rendered = {}
    duplicates = []
    for path, content in diagrams():
        rel = Path(os.path.normpath(path)).relative_to(ROOT)
        if not rel.parts or rel.parts[0] != "docs" or rel.suffix != ".svg":
            raise ValueError(f"diagram path must be a .svg under docs/: {rel.as_posix()}")
        if rel in rendered:
            duplicates.append(rel.as_posix())
        else:
            rendered[rel] = content.encode("utf-8")
    if duplicates:
        raise ValueError(f"duplicate diagram registration: {', '.join(duplicates)}")
    return rendered


def write_diagrams():
    rendered = render_diagrams()
    for rel, data in rendered.items():
        path = ROOT / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
        print(rel.as_posix())
    return 0


def _symlink_ancestor(rel):
    for parent in reversed(rel.parents):
        if parent != Path(".") and (ROOT / parent).is_symlink():
            return parent
    return None


def _scan_docs():
    svgs = set()
    errors = []
    try:
        docs_info = DOCS.lstat()
    except OSError as err:
        return svgs, [f"docs: cannot inspect directory ({err.strerror or err})"]
    if not stat.S_ISDIR(docs_info.st_mode):
        return svgs, ["docs: not a directory"]

    def on_error(err):
        target = Path(err.filename) if err.filename else DOCS
        try:
            label = target.relative_to(ROOT).as_posix()
        except ValueError:
            label = str(target)
        errors.append(f"{label}: cannot scan directory ({err.strerror or err})")

    for dirpath, dirnames, filenames in os.walk(DOCS, followlinks=False, onerror=on_error):
        dirnames.sort()
        filenames.sort()
        base = Path(dirpath)
        for name in dirnames:
            entry = base / name
            rel = entry.relative_to(ROOT)
            if name.endswith(".svg"):
                svgs.add(rel)
            elif entry.is_symlink():
                errors.append(f"{rel.as_posix()}: symlink directory under docs/ (remove it)")
        for name in filenames:
            if name.endswith(".svg"):
                svgs.add((base / name).relative_to(ROOT))
    return svgs, errors


def check_diagrams():
    rendered = render_diagrams()
    found, errors = _scan_docs()
    if not rendered:
        errors.append("scripts/diagrams.py: compared nothing (no diagrams registered)")

    compared = 0
    for rel, expected in rendered.items():
        path = ROOT / rel
        link = _symlink_ancestor(rel)
        if link is not None:
            errors.append(
                f"{rel.as_posix()}: reached through symlink {link.as_posix()} (remove it and run `just diagrams`)"
            )
            continue
        try:
            info = path.lstat()
        except FileNotFoundError:
            errors.append(f"{rel.as_posix()}: missing (run `just diagrams`)")
            continue
        except OSError as err:
            errors.append(f"{rel.as_posix()}: cannot inspect ({err.strerror or err}) (run `just diagrams`)")
            continue
        if not stat.S_ISREG(info.st_mode):
            errors.append(f"{rel.as_posix()}: not a regular file (remove it and run `just diagrams`)")
            continue
        try:
            actual = path.read_bytes()
        except OSError as err:
            errors.append(f"{rel.as_posix()}: cannot read ({err.strerror or err}) (run `just diagrams`)")
            continue
        compared += 1
        if actual != expected:
            errors.append(f"{rel.as_posix()}: differs from scripts/diagrams.py (run `just diagrams`)")

    for rel in sorted(found - rendered.keys()):
        path = ROOT / rel
        try:
            info = path.lstat()
        except OSError as err:
            errors.append(f"{rel.as_posix()}: cannot inspect ({err.strerror or err})")
            continue
        if not stat.S_ISREG(info.st_mode):
            errors.append(f"{rel.as_posix()}: not a regular file and not drawn by scripts/diagrams.py (remove it)")
        else:
            errors.append(
                f"{rel.as_posix()}: not drawn by scripts/diagrams.py (add it to scripts/diagrams.py or remove it)"
            )

    if not errors and compared == 0:
        errors.append("scripts/diagrams.py: compared nothing")
    if errors:
        for line in errors:
            print(line, file=sys.stderr)
        return 1
    noun = "SVG" if compared == 1 else "SVGs"
    print(f"compared {compared} {noun} under docs/ with scripts/diagrams.py")
    return 0


def main(argv=None):
    args = sys.argv[1:] if argv is None else argv
    try:
        if not args:
            return write_diagrams()
        if args == ["--check"]:
            return check_diagrams()
    except ValueError as err:
        print(f"diagrams: {err}", file=sys.stderr)
        return 1
    print("usage: python scripts/diagrams.py [--check]", file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main())
