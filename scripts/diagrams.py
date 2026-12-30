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


def style(extra=()):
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
        *extra,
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


def svg(width, height, title, desc, body, extra_css=()):
    return "\n".join([
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" width="{width}" height="{height}"'
        ' role="img" aria-labelledby="title desc">',
        f'<title id="title">{esc(title)}</title>',
        f'<desc id="desc">{esc(desc)}</desc>',
        style(extra_css),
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


MONO_CSS = "text.mono { font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace; }"
ACCENT_TEXT_CSS = "text.accent { fill: var(--accent); }"
TSPAN_MUTED_CSS = "tspan.muted { fill: var(--muted); }"
TSPAN_ACCENT_CSS = "tspan.accent { fill: var(--accent); }"
FRAME_SOFT_CSS = ".frame.soft { stroke: var(--line); stroke-width: 1.2; }"
FRAME_DASH_CSS = ".frame.dash { stroke: var(--line); stroke-width: 1.2; stroke-dasharray: 5 4; }"
FRAME_ACCENT_CSS = ".frame.accent { stroke: var(--accent); stroke-width: 1.6; }"
THICK_EDGE_CSS = ".edge.thick { stroke-width: 2.6; }"
MUTED_EDGE_CSS = ".edge.muted { stroke: var(--muted); stroke-width: 1.1; }"
MUTED_HEAD_CSS = ".head.muted { fill: var(--muted); }"
BRACE_CSS = ".brace { fill: none; stroke: var(--fg); stroke-width: 1.4; stroke-linecap: round; stroke-linejoin: round; }"
GUIDE_CSS = ".guide { fill: none; stroke: var(--line); stroke-width: 1; stroke-dasharray: 4 4; }"
GUIDE_ACCENT_CSS = ".guide.accent { stroke: var(--accent); stroke-width: 1.4; stroke-dasharray: 5 4; }"
GUIDE_SOLID_CSS = ".guide.solid { stroke: var(--fg); stroke-width: 1.4; stroke-dasharray: none; }"
BOX_ACCENT_CSS = ".box.accent { stroke: var(--accent); stroke-width: 1.6; }"


def _arrowhead(x1, y1, x2, y2, length=8, half=4.5, cls="head"):
    angle = math.atan2(y2 - y1, x2 - x1)
    p1 = (
        x2 - length * math.cos(angle) + half * math.sin(angle),
        y2 - length * math.sin(angle) - half * math.cos(angle),
    )
    p2 = (
        x2 - length * math.cos(angle) - half * math.sin(angle),
        y2 - length * math.sin(angle) + half * math.cos(angle),
    )
    return f'<polygon points="{x2:g},{y2:g} {p1[0]:.1f},{p1[1]:.1f} {p2[0]:.1f},{p2[1]:.1f}" class="{cls}"/>'


def _arrow_styled(points, cls="edge", head_cls="head", length=8, half=4.5, both=False):
    path = " ".join(("L" if i else "M") + f"{x:g} {y:g}" for i, (x, y) in enumerate(points))
    parts = [
        f'<path d="{path}" class="{cls}"/>',
        _arrowhead(*points[-2], *points[-1], length=length, half=half, cls=head_cls),
    ]
    if both:
        parts.append(_arrowhead(*points[1], *points[0], length=length, half=half, cls=head_cls))
    return "\n".join(parts)


def _frame(x, y, w, h, cls="frame", rx=10):
    return f'<rect x="{x:g}" y="{y:g}" width="{w:g}" height="{h:g}" rx="{rx:g}" class="{cls}"/>'


def _line(x1, y1, x2, y2, cls="lane"):
    return f'<line x1="{x1:g}" y1="{y1:g}" x2="{x2:g}" y2="{y2:g}" class="{cls}"/>'


def _brace_below(x1, x2, y, depth=12):
    mx = (x1 + x2) / 2
    r = min(6.0, (x2 - x1) / 6, depth / 2)
    my = y + depth / 2
    d = (
        f"M{x1:g} {y:g} "
        f"Q{x1:g} {my:g} {x1 + r:g} {my:g} "
        f"L{mx - r:g} {my:g} "
        f"Q{mx:g} {my:g} {mx:g} {y + depth:g} "
        f"Q{mx:g} {my:g} {mx + r:g} {my:g} "
        f"L{x2 - r:g} {my:g} "
        f"Q{x2:g} {my:g} {x2:g} {y:g}"
    )
    return f'<path d="{d}" class="brace"/>'


def _styled_text(x, y, s, size=13, cls="", anchor="start", bold=False, middle=False):
    lines = str(s).split("\n")
    step = size * 1.3
    y0 = y - (len(lines) - 1) * step / 2 if middle else y
    attrs = f'x="{x:g}" y="{y0:g}" font-size="{size:g}" text-anchor="{anchor}" dominant-baseline="middle"'
    if cls:
        attrs += f' class="{cls}"'
    if bold:
        attrs += ' font-weight="600"'
    spans = "".join(
        f'<tspan x="{x:g}" dy="{step if i else 0:g}">{esc(line)}</tspan>' for i, line in enumerate(lines)
    )
    return f"<text {attrs}>{spans}</text>"


def handbook_queue():
    """Overview of the queue: pockets, records, leases, idle/parked, and shed stores."""
    b = [text(16, 22, "One queue: pockets, records and leases", size=15, bold=True)]

    # Top row: consumer and publisher
    b.append(box(28, 46, 120, 34, "Consumer c1", fill="info", size=13, bold=True))
    b.append(_arrow_styled([(88, 80), (88, 150)], cls="edge accent", head_cls="head accent", both=True))
    b.append(text(98, 98, "lease: one consumer, one pocket", size=12))

    b.append(box(444, 46, 102, 34, "Publisher", fill="plain", size=13, bold=True))
    b.append(arrow([(495, 80), (495, 116)]))
    b.append(text(507, 98, "publish: key, rank, payload", size=12))

    # Main pocket order container
    b.append(_frame(16, 116, 602, 208, cls="frame soft"))
    b.append(text(104, 134, "Pocket order, front first", size=13, bold=True))
    b.append(text(606, 134, "records oldest first", size=12, muted=True, anchor="end"))

    # Pocket tenant-a (leased)
    b.append(box(28, 150, 254, 162, fill="none"))
    b.append(box(28, 150, 254, 28, "tenant-a · leased", fill="info", size=13, bold=True))
    b.append(_frame(28, 150, 254, 162, cls="frame accent", rx=6))
    b.append(box(38, 186, 234, 28, "k1 rank 2 · held", fill="info", size=12, bold=True))
    b.append('<path d="M43 214 L43 239 L48 239" class="edge muted"/>')
    b.append(box(48, 217, 224, 46, fill="none", dash=True))
    b.append(text(160, 231, "rank 3 · waiting", size=12, anchor="middle", bold=True))
    b.append(text(160, 249, "deferred until the lease ends", size=12, muted=True, anchor="middle"))
    b.append(box(38, 274, 234, 28, "k2 rank 1 · held, acked", fill="ok", size=12))

    # Pocket tenant-b (queued)
    b.append(box(296, 150, 148, 162, fill="none"))
    b.append(box(296, 150, 148, 28, "tenant-b · queued", fill="plain", size=12, bold=True))
    b.append(box(306, 186, 128, 28, "k1 rank 1", fill="plain", size=12))
    b.append(box(306, 222, 128, 28, "k2 rank 4", fill="plain", size=12))

    # Pocket tenant-c (queued)
    b.append(box(458, 150, 148, 162, fill="none"))
    b.append(box(458, 150, 148, 28, "tenant-c · queued", fill="plain", size=12, bold=True))
    b.append(box(468, 186, 128, 28, "k1 rank 1", fill="plain", size=12))

    # Right group: outside the pocket order
    b.append(_frame(632, 116, 182, 208, cls="frame dash"))
    b.append(text(644, 134, "Outside pocket order", size=12, muted=True, bold=True))
    b.append(box(644, 150, 158, 68, fill="none", dash=True))
    b.append(text(723, 174, "tenant-d · idle", size=12, anchor="middle", bold=True))
    b.append(text(723, 194, "no records", size=12, muted=True, anchor="middle"))
    b.append(box(644, 230, 158, 82, fill="warn"))
    b.append(text(723, 250, "tenant-e · parked", size=12, anchor="middle", bold=True))
    b.append(text(723, 278, "set aside after\nrepeated lapses", size=12, muted=True, anchor="middle", middle=True))

    # Bottom stores (full width for visual balance)
    b.append(_frame(16, 338, 798, 60, cls="frame soft"))
    b.append(box(28, 349, 192, 38, "superseded records", fill="warn", size=13, bold=True))
    b.append(box(234, 349, 152, 38, "dead letters", fill="bad", size=13, bold=True))
    b.append(text(404, 368, "kept until they expire", size=12, muted=True))

    desc = (
        "One queue in pocket order, front first: tenant-a leased by consumer c1, then queued "
        "tenant-b and tenant-c. Publishers send key, rank and payload. Each pocket holds one record "
        "per key, oldest first; in tenant-a, k1 rank 2 is held with rank 3 deferred until the lease "
        "ends, and k2 rank 1 is held and acked. Outside sit idle and parked pockets. Below sit "
        "superseded records and dead letters, kept until they expire."
    )
    return svg(
        830,
        412,
        "One queue: pockets, records and leases",
        desc,
        b,
        extra_css=(FRAME_SOFT_CSS, FRAME_DASH_CSS, FRAME_ACCENT_CSS, MUTED_EDGE_CSS),
    )


def handbook_record_life():
    """Timeline showing how higher ranks supersede, defer while held, and queue on lease end."""
    b = [text(16, 22, "The newest version of a record wins", size=15, bold=True)]

    # Lane headers and dividers
    b.append(text(16, 68, "Publisher", size=13, bold=True))
    b.append(_line(16, 114, 814, 114))
    b.append(text(16, 184, "Record k1\nin pachinko", size=13, bold=True, middle=True))
    b.append(_line(16, 250, 814, 250))
    b.append(text(16, 294, "Consumer c1", size=13, bold=True))

    # Lease-end vertical guide (stops cleanly at the bottom of the record bars)
    b.append(_line(652, 122, 652, 232, cls="guide"))

    # Middle lane: stored state bars (sub-row 2b) and waiting bar (sub-row 2a)
    b.append(box(138, 188, 96, 44, "rank 1\nqueued", fill="plain", size=12))
    b.append(box(238, 188, 162, 44, "rank 2\nqueued", fill="plain", size=12))
    b.append(box(404, 188, 140, 44, "rank 2\nheld", fill="info", size=12))
    b.append(box(484, 130, 164, 40, "rank 3 · waiting", fill="none", size=12, dash=True))
    b.append(box(548, 188, 100, 44, "rank 2\nheld, acked", fill="ok", size=12))
    b.append(box(656, 188, 76, 44, "rank 3\nqueued", fill="plain", size=12))
    b.append(box(736, 188, 78, 44, "rank 3\nheld", fill="info", size=12))

    # Inline transition notes in open sub-row 2a space
    b.append(text(264, 152, "replaces r1", size=12, muted=True))
    b.append(text(368, 152, "r2 stays", size=12, muted=True))
    b.append(arrow([(648, 150), (688, 150), (688, 188)], accent=True))
    b.append(text(704, 150, "r2 consumed", size=12, muted=True))

    # Publisher actions (top lane)
    b.append(text(158, 56, "publish r1", size=12, anchor="middle", bold=True))
    b.append(text(158, 72, "→ created", size=12, muted=True, anchor="middle"))
    b.append(arrow([(158, 84), (158, 188)]))

    b.append(text(254, 56, "publish r2", size=12, anchor="middle", bold=True))
    b.append(text(254, 72, "→ superseded", size=12, muted=True, anchor="middle"))
    b.append(arrow([(254, 84), (254, 188)]))

    b.append(text(358, 56, "publish r1 late", size=12, anchor="middle", bold=True))
    b.append(text(358, 72, "→ stale", size=12, muted=True, anchor="middle"))
    b.append(arrow([(358, 84), (358, 188)], dash=True))

    b.append(text(500, 56, "publish r3", size=12, anchor="middle", bold=True))
    b.append(text(500, 72, "→ superseded", size=12, muted=True, anchor="middle"))
    b.append(arrow([(500, 84), (500, 130)], accent=True))

    # Consumer actions (bottom lane)
    b.append(arrow([(420, 232), (420, 274)]))
    b.append(text(420, 288, "pull", size=12, anchor="middle", bold=True))
    b.append(text(420, 304, "hands out r2", size=12, muted=True, anchor="middle"))

    b.append(arrow([(564, 274), (564, 232)]))
    b.append(text(564, 288, "ack r2", size=12, anchor="middle", bold=True))
    b.append(text(564, 304, "stays held", size=12, muted=True, anchor="middle"))

    b.append(arrow([(652, 274), (652, 234)], accent=True))
    b.append(text(652, 288, "release", size=12, anchor="middle", bold=True))
    b.append(text(652, 304, "lease ends", size=12, muted=True, anchor="middle"))

    b.append(arrow([(754, 232), (754, 274)]))
    b.append(text(754, 288, "pull", size=12, anchor="middle", bold=True))
    b.append(text(754, 304, "hands out r3", size=12, muted=True, anchor="middle"))

    desc = (
        "Timeline with Publisher, Record k1 in pachinko, and Consumer c1. Publish rank 1 creates "
        "and queues it. Publish rank 2 supersedes and replaces rank 1. Late publish rank 1 answers "
        "stale; rank 2 stays queued. Pull hands rank 2 to c1 as held. Publish rank 3 answers "
        "superseded and waits deferred. Ack marks rank 2 acked while still held. Release ends the "
        "lease, consuming rank 2 and queueing rank 3. Pull hands out rank 3."
    )
    return svg(
        830,
        326,
        "The newest version of a record wins",
        desc,
        b,
        extra_css=(GUIDE_CSS,),
    )


def handbook_effects_boundary():
    """Crate dependency direction and the effects boundary between libpachinko and pachinko."""
    b = [text(16, 22, "Every effect stays outside the library", size=15, bold=True)]

    # Left crate: libpachinko
    b.append(_frame(16, 46, 358, 214))
    b.append(text(30, 66, "libpachinko", size=14, bold=True))
    b.append(text(122, 66, "library", size=12, muted=True))
    b.append(box(30, 88, 160, 64, "Domain:\nthe queue's rules", fill="plain", size=13))
    b.append(box(30, 178, 160, 64, "Fakes,\nfor tests", fill="plain", size=13))

    # Effect traits on libpachinko's right edge
    b.append(box(280, 88, 94, 154, "Effect\ntraits", fill="plain", size=13, bold=True))
    b.append(_frame(280, 88, 94, 154, cls="frame accent", rx=6))

    b.append(arrow([(190, 120), (280, 120)]))
    b.append(text(235, 106, "uses", size=12, muted=True, anchor="middle"))
    b.append(arrow([(190, 210), (280, 210)], dash=True))
    b.append(text(235, 196, "implements", size=12, muted=True, anchor="middle"))

    # Dependency arrow and trait implementation across the crate boundary
    b.append(_arrow_styled([(476, 82), (374, 82)], cls="edge thick", length=10, half=5.5))
    b.append(text(425, 64, "depends on", size=13, anchor="middle", bold=True))
    b.append(arrow([(490, 184), (374, 184)], dash=True))
    b.append(text(425, 168, "implements", size=12, muted=True, anchor="middle"))

    # Right crate: pachinko
    b.append(_frame(476, 46, 168, 214))
    b.append(text(490, 66, "pachinko", size=14, bold=True))
    b.append(text(566, 66, "service", size=12, muted=True))
    b.append(box(490, 134, 140, 100, "Real\nimplementations", fill="plain", size=13))

    # Outside world
    b.append(arrow([(630, 184), (678, 184)]))
    b.append(_frame(678, 46, 136, 214, cls="frame dash"))
    b.append(text(746, 62, "Outside world", size=12, muted=True, anchor="middle"))
    effects = ("clock", "randomness", "filesystem", "network", "environment", "threads")
    for i, name in enumerate(effects):
        b.append(box(690, 76 + i * 29, 112, 24, name, fill="plain", size=12))

    b.append(text(16, 280, "Design: no effect trait exists yet", size=12, muted=True))

    desc = (
        "Architecture of the two crates. The library libpachinko holds the domain rules, fakes for "
        "tests, and effect traits on its right edge. The service pachinko depends on libpachinko, "
        "never the reverse, and holds the real implementations. Both the fakes and the real "
        "implementations implement the effect traits. Only pachinko reaches the outside world: "
        "clock, randomness, filesystem, network, environment and threads. Design note: no effect "
        "trait exists yet."
    )
    return svg(
        830,
        298,
        "Every effect stays outside the library",
        desc,
        b,
        extra_css=(FRAME_DASH_CSS, FRAME_ACCENT_CSS, THICK_EDGE_CSS),
    )


def handbook_one_tick():
    """The five steps of one tick, tie-breaking orders, and one worked example."""
    b = [text(16, 22, "What one tick does, in order", size=15, bold=True)]

    steps = (
        (16, 112, "1. Read the\nclock once", "plain", None),
        (146, 166, "2. Lapse\ndue leases", "info", "earliest expires_at,\nthen grant order"),
        (330, 182, "3. Remove due\nsuperseded records", "warn", "earliest expires_at,\nthen creation order"),
        (530, 166, "4. Remove due\ndead letters", "bad", "earliest expires_at,\nthen creation order"),
        (714, 100, "5. Report", "plain", None),
    )
    for i, (x, w, label, fill, order_note) in enumerate(steps):
        if i:
            prev_x, prev_w = steps[i - 1][0], steps[i - 1][1]
            b.append(arrow([(prev_x + prev_w, 72), (x, 72)]))
        b.append(box(x, 44, w, 56, label, fill=fill, size=13, bold=True))
        if order_note:
            b.append(text(x + w / 2, 124, order_note, size=12, muted=True, anchor="middle", middle=True))

    b.append(_line(16, 154, 814, 154))

    # Worked example on one line
    b.append(text(16, 188, "At time 60:", size=12, bold=True))
    b.append(box(102, 172, 134, 32, "lease A · due 10", fill="info", size=12))
    b.append(arrow([(236, 188), (252, 188)]))
    b.append(box(252, 172, 154, 32, "superseded · due 53", fill="warn", size=12))
    b.append(arrow([(406, 188), (422, 188)]))
    b.append(box(422, 172, 160, 32, "dead letter · due 13", fill="bad", size=12))
    b.append(text(600, 188, "category comes before deadline", size=12, muted=True))

    desc = (
        "One tick runs five steps in order: read the clock once, lapse due leases, remove due "
        "superseded records, remove due dead letters, and report. Leases run by earliest "
        "expires_at then grant order; superseded records and dead letters each run by earliest "
        "expires_at then creation order. Example at time 60: lease A due at 10 runs first, then "
        "the superseded record due at 53, then the dead letter due at 13, because category comes "
        "before deadline."
    )
    return svg(830, 224, "What one tick does, in order", desc, b)


def handbook_record_path():
    """How PUT /records/{*name} splits a path at the last slash."""
    prefix = "PUT /records/"
    pocket = "my-bucket/2026"
    slash = "/"
    record = "receipt.pdf"
    full = prefix + pocket + slash + record

    width = 760
    fs = 24
    cw = fs * 0.602
    total_w = len(full) * cw
    x0 = (width - total_w) / 2

    pocket_x1 = x0 + len(prefix) * cw
    pocket_x2 = x0 + len(prefix + pocket) * cw
    slash_cx = pocket_x2 + cw / 2
    record_x1 = pocket_x2 + cw
    record_x2 = x0 + total_w

    b = [text(18, 22, "How PUT /records/{*name} splits a name", size=15, bold=True)]

    # Marker above the last slash
    b.append(_styled_text(slash_cx, 54, "the last / divides them", size=12, cls="accent", anchor="middle", bold=True))
    b.append(arrow([(slash_cx, 66), (slash_cx, 88)], accent=True))

    # Path bar and dividing-slash highlight
    b.append(box(74, 88, 612, 50, fill="plain"))
    b.append(f'<rect x="{pocket_x2:.1f}" y="94" width="{cw:.1f}" height="38" rx="4" class="box none accent"/>')

    path_el = (
        f'<text x="{x0:.1f}" y="113" font-size="{fs}" font-weight="600" '
        f'text-anchor="start" dominant-baseline="middle" '
        f'textLength="{total_w:.1f}" lengthAdjust="spacing" class="mono">'
        f'<tspan class="muted">{esc(prefix)}</tspan>'
        f"<tspan>{esc(pocket)}</tspan>"
        f'<tspan class="accent">{esc(slash)}</tspan>'
        f"<tspan>{esc(record)}</tspan>"
        "</text>"
    )
    b.append(path_el)

    # Braces and labels beneath pocket_key and record_key
    b.append(_brace_below(pocket_x1 + 2, pocket_x2 - 2, 146, depth=12))
    pocket_cx = (pocket_x1 + pocket_x2) / 2
    b.append(_styled_text(pocket_cx, 176, "pocket_key", size=13, cls="mono", anchor="middle", bold=True))
    b.append(text(pocket_cx, 194, "one or more segments", size=12, muted=True, anchor="middle"))

    b.append(_brace_below(record_x1 + 2, record_x2 - 2, 146, depth=12))
    record_cx = (record_x1 + record_x2) / 2
    b.append(_styled_text(record_cx, 176, "record_key", size=13, cls="mono", anchor="middle", bold=True))
    b.append(text(record_cx, 194, "one segment", size=12, muted=True, anchor="middle"))

    desc = (
        "The path PUT /records/my-bucket/2026/receipt.pdf split at its last slash. Everything "
        "after /records/ up to the last slash, my-bucket/2026, is the pocket_key, which has one "
        "or more segments. The final segment after the last slash, receipt.pdf, is the record_key, "
        "which has one segment."
    )
    return svg(
        width,
        214,
        "How PUT /records/{*name} splits a name",
        desc,
        b,
        extra_css=(MONO_CSS, ACCENT_TEXT_CSS, TSPAN_MUTED_CSS, TSPAN_ACCENT_CSS, BRACE_CSS, BOX_ACCENT_CSS),
    )


def handbook_shutdown():
    """Timeline of graceful shutdown across the two --shutdown-grace-ms windows."""
    b = [text(16, 22, "Shutdown, step by step", size=15, bold=True)]

    # Column boundaries
    x_serve, x_sig, x_mid, x_exit = 164, 264, 496, 728
    win_w = 224

    # Top event headers, equal-length window spans, and descriptions
    b.append(text(x_serve + 48, 88, "Serving", size=12, muted=True, anchor="middle"))
    b.append(text(x_sig, 48, "SIGTERM or SIGINT", size=13, anchor="middle", bold=True))
    b.append(text(x_exit, 48, "Process exits", size=13, anchor="middle", bold=True))

    b.append(
        _arrow_styled(
            [(x_sig + 6, 65), (x_mid - 6, 65)],
            cls="edge muted",
            head_cls="head muted",
            length=6,
            half=3.5,
            both=True,
        )
    )
    b.append(text(x_sig + 4 + win_w / 2, 80, "Window 1: --shutdown-grace-ms", size=12, anchor="middle", bold=True))
    b.append(text(x_sig + 4 + win_w / 2, 97, "ends early if no request left", size=12, muted=True, anchor="middle"))

    b.append(
        _arrow_styled(
            [(x_mid + 6, 65), (x_exit - 6, 65)],
            cls="edge muted",
            head_cls="head muted",
            length=6,
            half=3.5,
            both=True,
        )
    )
    b.append(text(x_mid + 4 + win_w / 2, 80, "Window 2: --shutdown-grace-ms", size=12, anchor="middle", bold=True))
    b.append(text(x_mid + 4 + win_w / 2, 97, "drain remaining tasks", size=12, muted=True, anchor="middle"))

    # Lane labels and baselines (ending at Process exits for lanes 1-4)
    lane_names = (
        ("GET /readyz", 128, x_exit),
        ("New connections", 168, x_exit),
        ("Requests in flight", 208, x_exit),
        ("Queue", 248, x_exit),
        ("Remaining tasks", 288, x_exit + 6),
    )
    for name, cy, x_end in lane_names:
        b.append(text(16, cy, name, size=13, bold=True))
        b.append(_line(x_serve, cy, x_end, cy))

    # Vertical timeline guides behind the state bars
    b.append(_line(x_sig, 60, x_sig, 312, cls="guide accent"))
    b.append(_line(x_mid, 60, x_mid, 312, cls="guide"))
    b.append(_line(x_exit, 60, x_exit, 312, cls="guide solid"))

    # Lane 1: GET /readyz
    b.append(box(x_serve, 114, 96, 28, "204", fill="plain", size=12))
    b.append(box(x_sig + 4, 114, 456, 28, "503 at once", fill="bad", size=12, bold=True))

    # Lane 2: New connections
    b.append(box(x_serve, 154, 96, 28, "accepted", fill="plain", size=12))
    b.append(box(x_sig + 4, 154, 456, 28, "refused at once", fill="bad", size=12, bold=True))

    # Lane 3: Requests in flight
    b.append(box(x_serve, 194, 96, 28, "served", fill="plain", size=12))
    b.append(box(x_sig + 4, 194, win_w, 28, "may finish", fill="warn", size=12))

    # Lane 4: Queue
    b.append(box(x_serve, 234, 328, 28, "runs until first window ends", fill="plain", size=12))
    b.append(box(x_mid + 4, 234, win_w, 28, "stopped", fill="none", size=12, dash=True))

    # Lane 5: Remaining tasks
    b.append(box(x_serve, 274, 328, 28, "running", fill="plain", size=12))
    b.append(box(x_mid + 4, 274, win_w, 28, "end during second window", fill="warn", size=12))
    b.append(box(x_exit + 6, 270, 82, 36, "any left\naborted", fill="bad", size=12, bold=True))

    # Footnote
    b.append(
        text(
            16,
            332,
            "With a grace of 0 the first window is skipped and the second lasts 1 second.",
            size=12,
            muted=True,
        )
    )

    desc = (
        "Shutdown timeline from SIGTERM or SIGINT across two windows, each up to "
        "--shutdown-grace-ms. At the signal, GET /readyz returns 503 and new connections are "
        "refused at once. In-flight requests may finish in window 1, ending early when none "
        "remain. The queue runs until window 1 ends, then stops. Remaining tasks finish in "
        "window 2; any left are aborted, then the process exits. With grace 0, window 1 is "
        "skipped and window 2 lasts 1 second."
    )
    return svg(
        830,
        350,
        "Shutdown, step by step",
        desc,
        b,
        extra_css=(GUIDE_CSS, GUIDE_ACCENT_CSS, GUIDE_SOLID_CSS, MUTED_EDGE_CSS, MUTED_HEAD_CSS),
    )


DECISION_DIAGRAMS = {
    "defect.svg": defect,
    "held-record.svg": held_record,
    "lease-end.svg": lease_end,
    "positions.svg": positions,
}

HANDBOOK_DIAGRAMS = {
    DOCS / "project" / "terminology" / "queue.svg": handbook_queue,
    DOCS / "project" / "terminology" / "record-life.svg": handbook_record_life,
    DOCS / "explanation" / "architecture" / "effects-boundary.svg": handbook_effects_boundary,
    DOCS / "explanation" / "tick-order" / "one-tick.svg": handbook_one_tick,
    DOCS / "reference" / "http-api" / "record-path.svg": handbook_record_path,
    DOCS / "reference" / "http-api" / "shutdown.svg": handbook_shutdown,
}


def diagrams():
    for name, draw in DECISION_DIAGRAMS.items():
        yield DECISION_0020 / name, draw()
    for name, flow in TICK_FLOWS.items():
        yield TICK_ORDER / name, tick_flow(*flow)
    for name, timeline in TICK_TIMELINES.items():
        yield TICK_ORDER / name, tick_timeline(*timeline)
    for path, draw in HANDBOOK_DIAGRAMS.items():
        yield path, draw()


def render_diagrams():
    """Render every registered diagram to UTF-8 bytes, refusing duplicate paths."""
    rendered = {}
    for path, content in diagrams():
        if path in rendered:
            raise ValueError(f"duplicate diagram registration: {path.relative_to(ROOT)}")
        rendered[path] = content.encode("utf-8")
    return rendered


def write_diagrams():
    for path, data in render_diagrams().items():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
        print(path.relative_to(ROOT))
    return 0


def check_diagrams():
    """Verify every SVG under docs/ matches scripts/diagrams.py without writing."""
    expected = render_diagrams()

    def fail(err):
        raise err

    found = set()
    for dirpath, dirnames, filenames in os.walk(DOCS, onerror=fail):
        base = Path(dirpath)
        for name in (*dirnames, *filenames):
            if name.lower().endswith(".svg"):
                found.add(base / name)
    problems = []
    if not expected:
        problems.append("scripts/diagrams.py: compared nothing (no diagrams registered)")
    for path in sorted(expected.keys() | found):
        rel = path.relative_to(ROOT)
        if path not in expected:
            problems.append(
                f"{rel}: not drawn by scripts/diagrams.py (draw it there and run `just diagrams`, or remove it)"
            )
        elif path not in found:
            problems.append(f"{rel}: missing (run `just diagrams`)")
        elif path.is_symlink() or not path.is_file():
            problems.append(f"{rel}: not a regular file (remove it and run `just diagrams`)")
        elif path.read_bytes() != expected[path]:
            problems.append(f"{rel}: differs from scripts/diagrams.py (run `just diagrams`)")
    if problems:
        for line in problems:
            print(line, file=sys.stderr)
        return 1
    print(f"compared {len(expected)} SVGs under docs/ with scripts/diagrams.py")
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
