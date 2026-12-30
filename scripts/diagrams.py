"""Draw and check the SVG diagrams embedded in the handbook.

Run it through `just diagrams` to redraw, or with `--check` (run by `just
check-docs` and the `diagrams` pre-commit hook) to verify every SVG under
`docs/` matches this script byte for byte without writing anything. The script
owns each diagram's layout and words: edit it and rerun `just diagrams`, never
the SVG. Standard library only. Every SVG carries its own light and dark
colours, chosen by `prefers-color-scheme`, and an opaque background, so it
stays legible when the page's theme and the reader's system theme differ.

Decision and handbook diagrams illustrate the design in docs/specs/pachinko.allium and
docs/reference/http-api.md. The nine in TICK_FLOWS and TICK_TIMELINES show the removed
implementations, and no page embeds them.
"""

import math
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DOCS = ROOT / "docs"
DECISIONS = DOCS / "decisions"
TICK_ORDER = DOCS / "explanation" / "tick-order"

LIGHT = {
    "bg": "#ffffff", "fg": "#1f2328", "muted": "#59636e", "line": "#d1d9e0",
    "box": "#f6f8fa", "info": "#ddf4ff", "ok": "#dafbe1", "warn": "#fff8c5",
    "bad": "#ffebe9", "accent": "#0969da",
}
DARK = {
    "bg": "#0d1117", "fg": "#e6edf3", "muted": "#a0a8b1", "line": "#3d444d",
    "box": "#151b23", "info": "#0c2d6b", "ok": "#0f3d1d", "warn": "#3b2e00",
    "bad": "#5d0f12", "accent": "#4493f8",
}
MONO = "ui-monospace, SFMono-Regular, Menlo, Consolas, monospace"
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


def text(x, y, s, size=13, muted=False, anchor="start", bold=False, middle=False, mono=False):
    lines = str(s).split("\n")
    step = size * 1.3
    y0 = y - (len(lines) - 1) * step / 2 if middle else y
    attrs = f'x="{x:g}" y="{y0:g}" font-size="{size:g}" text-anchor="{anchor}" dominant-baseline="middle"'
    if muted:
        attrs += ' class="muted"'
    if bold:
        attrs += ' font-weight="600"'
    if mono:
        attrs += f' style="font-family: {MONO}"'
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


def frame(x, y, w, h):
    return f'<rect x="{x:g}" y="{y:g}" width="{w:g}" height="{h:g}" rx="10" class="frame"/>'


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
    """Diagram A: two defects of settling a record at once, before decision 0020."""
    b = [text(130, 14, "One version shed twice", bold=True)]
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
    b.append(text(130, top + 14, "One lease handed k twice", bold=True))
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
        "Two timelines under the rules before decision 0020. One version shed twice: consumer c1 pulls k at "
        "rank 1; a publish of rank 2 makes Supersede shed rank 1, which c1 still holds, into the superseded "
        "queue; c1's nack then makes rank 1 a dead letter too. One lease handed k twice: under lease L, c1 pulls k at "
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


def effects_boundary():
    """Decision 0003: which crate holds the trait, the fake and the real implementation."""
    b = [frame(16, 34, 360, 176), text(30, 52, "libpachinko: performs no effect", bold=True)]
    b.append(box(36, 104, 120, 44, "domain code", fill="info", bold=True))
    b.append(box(236, 104, 120, 44, "effect trait", bold=True))
    b.append(arrow([(156, 126), (236, 126)]))
    b.append(text(196, 114, "calls", size=12, anchor="middle"))
    b.append(box(236, 172, 120, 28, "fake", fill="ok", size=12))
    b.append(arrow([(296, 172), (296, 148)], dash=True))
    b.append(text(226, 186, "tests use it", size=11, muted=True, anchor="end"))
    b += [frame(520, 34, 224, 176), text(534, 52, "pachinko: the service", bold=True)]
    b.append(box(556, 104, 150, 44, "real implementation", fill="warn", bold=True))
    b.append(arrow([(556, 126), (356, 126)]))
    b.append(text(448, 114, "implements", size=12, anchor="middle"))
    b.append(arrow([(631, 148), (631, 236)]))
    b.append(text(641, 176, "performs", size=12))
    b.append(box(346, 236, 398, 30, "clock · randomness · files · network · environment · threads", size=12, dash=True))
    return svg(
        760, 282,
        "The effects boundary between the two crates",
        "The library, libpachinko, holds the domain code, the effect trait it calls, and a fake that "
        "tests use. The service, pachinko, holds the real implementation of the trait, which is the only "
        "code that performs the effect: the clock, randomness, files, the network, the environment or threads.",
        b,
    )


def owner_task():
    """Decision 0019: one task owns the queue."""
    b = [box(16, 92, 112, 52, "publishers\nand consumers", size=12)]
    b += [frame(196, 28, 548, 226), text(210, 46, "pachinko, one process", bold=True)]
    for i in (2, 1, 0):
        b.append(box(216 + 6 * i, 92 - 6 * i, 112, 52, "" if i else "axum handlers", size=12))
    b.append(arrow([(128, 118), (216, 118)]))
    b.append(text(162, 98, "HTTP/1.1\nJSON", size=11, muted=True, anchor="middle", middle=True))
    b.append(box(478, 86, 124, 64, "owner task:\nowns the queue", fill="info", bold=True))
    b.append(arrow([(340, 104), (478, 104)]))
    b.append(text(409, 92, "commands (bounded)", size=12, anchor="middle"))
    b.append(arrow([(478, 134), (328, 134)], dash=True))
    b.append(text(409, 146, "reply", size=12, anchor="middle"))
    b.append(text(540, 70, "one order, no mutex", size=11, muted=True, anchor="middle"))
    b.append(box(216, 194, 112, 36, "sweep timer", fill="warn", size=12))
    b.append(arrow([(328, 212), (540, 212), (540, 150)], accent=True))
    b.append(text(434, 200, "tick: own lane, polled first", size=12, anchor="middle"))
    b.append(box(650, 92, 78, 52, "records\nin memory", size=12))
    b.append(arrow([(602, 118), (650, 118)]))
    b.append(text(689, 166, "behind the\nPocketRecords\ntrait", size=11, muted=True, anchor="middle"))
    return svg(
        760, 270,
        "One task owns the queue",
        "Publishers and consumers send HTTP/1.1 requests with JSON bodies to concurrent axum handlers. Each "
        "handler sends a command on a bounded channel to one owner task and waits for its reply. The sweep "
        "timer sends ticks on a lane of its own, which the owner polls first. The owner applies every command "
        "and tick in one order, without a mutex, and keeps the records in memory behind the PocketRecords trait.",
        b,
    )


def late_action():
    """Decision 0019: a late action succeeds only if the owner applies it before the tick."""
    b = []
    x_grant, x_due, x_first, x_second, x_end = 150, 330, 440, 590, 744

    def row(top, title):
        b.append(text(16, top, title, bold=True))
        b.append(f'<line x1="{x_grant}" y1="{top + 92}" x2="{x_end}" y2="{top + 92}" class="lane"/>')
        b.append(text(16, top + 57, "the lease", size=12, muted=True))
        b.append(text(16, top + 92, "what the owner\napplies", size=12, muted=True, middle=True))
        b.append(box(x_grant, top + 42, x_due - x_grant, 30, "active", fill="info", size=12))
        b.append(box(x_due, top + 42, x_first - x_due, 30, "overdue", fill="warn", size=12, dash=True))
        b.append(f'<line x1="{x_due}" y1="{top + 30}" x2="{x_due}" y2="{top + 98}" class="edge dash"/>')
        b.append(text(x_due, top + 22, "expires_at", size=12, muted=True, anchor="middle"))
        for x in (x_first, x_second):
            b.append(f'<line x1="{x}" y1="{top + 72}" x2="{x}" y2="{top + 98}" class="edge"/>')

    row(16, "The late action is applied first: it succeeds")
    b.append(box(x_first, 58, x_end - x_first, 30, "extended to a new expires_at", fill="ok", size=12))
    b.append(text(x_first, 126, "late ack", size=12, bold=True, anchor="middle"))
    b.append(text(x_second, 126, "tick: nothing due", size=12, anchor="middle"))
    b.append(text(x_grant, 148, "A pull, nack or renew extends the lease too. A release ends it.", size=11, muted=True))
    row(184, "The tick is applied first: the action is too late")
    b.append(box(x_first, 226, x_end - x_first, 30, "ended", fill="none", size=12, dash=True))
    b.append(text(x_first, 294, "tick: lapses it", size=12, bold=True, anchor="middle"))
    b.append(text(x_second, 294, "late ack: LeaseNotActive", size=12, anchor="middle"))
    b.append(text(x_grant, 316, "A pull is not refused: it starts again and claims the front pocket.", size=11, muted=True))
    return svg(
        760, 332,
        "A late action against the tick",
        "Two timelines of one lease that is past its expires_at but has not lapsed. In the first, the owner "
        "applies a late ack before the tick: the ack succeeds and extends the lease, and the tick finds nothing "
        "due. A pull, nack or renew extends the lease too, and a release ends it. In the second, the owner "
        "applies the tick first: the lease lapses, and the late ack is refused with LeaseNotActive. A late pull "
        "is not refused; it claims the front pocket as a new pull.",
        b,
    )


def pocket_states():
    """Decision 0023: a pocket has a position only while queued or leased."""
    b = [frame(124, 34, 352, 212), text(138, 52, "has a position", bold=True)]
    b += [frame(588, 34, 156, 212), text(602, 52, "no position", bold=True)]
    b.append(box(146, 120, 92, 40, "queued", fill="info", bold=True))
    b.append(box(364, 120, 92, 40, "leased", fill="info", bold=True))
    b.append(box(618, 78, 96, 40, "idle", fill="none", bold=True))
    b.append(box(618, 172, 96, 40, "parked", fill="none", bold=True))
    b.append(text(16, 140, "first publish", size=12))
    b.append(arrow([(90, 140), (146, 140)]))
    b.append(arrow([(238, 140), (364, 140)]))
    b.append(text(301, 129, "pull: kept", size=12, anchor="middle"))
    b.append(arrow([(400, 120), (400, 88), (202, 88), (202, 120)]))
    b.append(text(301, 77, "release, records left: new, at the back", size=11, anchor="middle"))
    b.append(arrow([(400, 160), (400, 196), (202, 196), (202, 160)], accent=True))
    b.append(text(301, 209, "lapse, records left: kept", size=11, anchor="middle"))
    b.append(arrow([(456, 132), (618, 98)]))
    b.append(text(482, 96, "no records left:\ncleared", size=11))
    b.append(arrow([(456, 148), (618, 190)]))
    b.append(text(482, 188, "lapse at the\nlimit: cleared", size=11))
    b.append('<path d="M714 98 L730 98 L730 268 M666 212 L666 268" class="edge"/>')
    b.append(arrow([(730, 268), (172, 268), (172, 160)]))
    b.append(text(420, 258, "a publish revives it: new, at the back", size=11, anchor="middle"))
    return svg(
        760, 284,
        "When a pocket has a position",
        "A pocket has a position only while it is queued or leased. The first publish gives it one. A pull keeps "
        "it. A release with records left gives it a new one at the back. A lapse with records left keeps it. A "
        "release, or a lapse below the expiry limit, that leaves no records makes the pocket idle and clears it. "
        "A lapse at the expiry limit parks the pocket and clears it. A publish revives an idle or parked pocket "
        "with a new position at the back.",
        b,
    )


def lease_id():
    """Decision 0025: the 128 bits of a lease id."""
    x0, unit = 16, 728 / 128
    fields = [
        (48, "Unix milliseconds: the claim's held time", "info", "48 bits"),
        (4, "7", "plain", "4"),
        (12, "counter", "ok", "12"),
        (2, "", "plain", "2"),
        (62, "counter, continued", "ok", "62"),
    ]
    b = [text(16, 18, "A lease id: one UUID version 7, 128 bits", bold=True)]
    x = x0
    for bits, label, fill, size in fields:
        b.append(box(x, 40, bits * unit, 40, label, fill=fill, size=12))
        b.append(text(x + bits * unit / 2, 92, size, size=11, muted=True, anchor="middle"))
        x += bits * unit
    ver, var = x0 + 50 * unit, x0 + 65 * unit
    b.append(text(ver, 30, "version", size=11, muted=True, anchor="middle"))
    b.append(text(var, 30, "variant", size=11, muted=True, anchor="middle"))
    b.append(text(16, 132, "The 74 counter bits", bold=True))
    b.append(text(16, 166, "new millisecond", size=12))
    b.append(box(150, 150, 34, 32, "0", size=12))
    b.append(box(184, 150, 420, 32, "64 random bits, drawn once when the service starts", fill="warn", size=12))
    b.append(box(604, 150, 140, 32, "000000000", size=12))
    b.append(text(167, 194, "guard", size=11, muted=True, anchor="middle"))
    b.append(text(674, 194, "9 bits", size=11, muted=True, anchor="middle"))
    b.append(text(16, 226, "same millisecond", size=12))
    b.append(box(150, 210, 594, 32, "the last id's counter + 1", fill="ok", size=12))
    return svg(
        760, 258,
        "The bits of a lease id",
        "A lease id is a UUID version 7 of 128 bits: 48 bits of Unix milliseconds, the claim's held time; "
        "4 version bits, 7; 12 counter bits; 2 variant bits; and 62 more counter bits. In a new millisecond the "
        "74 counter bits start from a zero guard bit, 64 random bits drawn once when the service starts, and "
        "nine zero bits. In the same millisecond the counter is the last id's counter plus one.",
        b,
    )


def clock_reading():
    """Decision 0026: the service's clock beside the wall clock, stepped and suspended."""
    b = []

    def axes(x, title):
        b.append(text(x, 18, title, bold=True))
        b.append(f'<path d="M{x} 36 L{x} 214 L{x + 344} 214" class="edge"/>')
        b.append(text(x + 8, 42, "reading", size=11, muted=True))
        b.append(text(x + 344, 228, "true time", size=11, muted=True, anchor="end"))

    axes(16, "The wall clock is stepped")
    b.append('<path d="M46 200 L136 155 L136 187 L236 137 L236 87 L340 35" class="edge dash"/>')
    b.append('<path d="M46 200 L346 50" class="edge accent" stroke-width="2.4"/>')
    b.append('<circle cx="46" cy="200" r="4" class="head accent"/>')
    b.append(text(56, 205, "read once at start", size=11, muted=True))
    b.append(text(162, 192, "stepped back", size=11, muted=True))
    b.append(text(228, 84, "stepped forward", size=11, muted=True, anchor="end"))
    axes(400, "The machine is suspended")
    b.append('<rect x="520" y="36" width="84" height="178" class="box plain" stroke="none"/>')
    b.append(text(562, 50, "asleep", size=11, muted=True, anchor="middle"))
    b.append('<path d="M430 200 L730 50" class="edge dash"/>')
    b.append('<path d="M430 200 L520 155 L604 155 L730 92" class="edge accent" stroke-width="2.4"/>')
    b.append('<circle cx="430" cy="200" r="4" class="head accent"/>')
    b.append(text(744, 168, "behind until a restart:\na lease lasts its\nawake time", size=11, muted=True, anchor="end"))
    b.append('<path d="M16 252 L46 252" class="edge accent" stroke-width="2.4"/>')
    b.append(text(54, 252, "the service's clock: wall clock at start, plus monotonic time", size=12))
    b.append('<path d="M430 252 L460 252" class="edge dash"/>')
    b.append(text(468, 252, "the wall clock", size=12))
    return svg(
        760, 268,
        "The service's clock against the wall clock",
        "Two charts of a clock's reading against true time. In the first, the wall clock is stepped back and "
        "later forward; the service's clock, read from the wall clock once at start and then advanced by "
        "monotonic time, rises steadily through both steps. In the second, the machine is suspended: the "
        "service's clock stands still while it sleeps and stays behind until a restart, so a lease lasts its "
        "awake time.",
        b,
    )


def name_split():
    """Decision 0030: the raw path is split at its last literal slash."""
    b = [text(16, 18, "Split the raw path at the last literal slash, then decode", bold=True)]
    b.append(text(16, 60, "PUT /records/", size=14, muted=True, mono=True))
    b.append(box(130, 42, 230, 36, "", fill="info"))
    b.append(text(245, 60, "my-bucket/2026/invoices", size=14, anchor="middle", mono=True))
    b.append(text(374, 60, "/", size=16, anchor="middle", bold=True, mono=True))
    b.append(box(388, 42, 130, 36, "", fill="ok"))
    b.append(text(453, 60, "receipt.pdf", size=14, anchor="middle", mono=True))
    b.append(text(245, 94, "pocket_key", size=12, anchor="middle", mono=True))
    b.append(arrow([(374, 106), (374, 74)], accent=True))
    b.append(text(374, 116, "last slash", size=11, muted=True, anchor="middle"))
    b.append(text(453, 94, "record_key", size=12, anchor="middle", mono=True))
    b.append('<line x1="16" y1="138" x2="744" y2="138" class="lane"/>')
    b.append(text(16, 160, "Why not decode first: an encoded slash would move the boundary", bold=True))
    b.append(text(16, 200, "/records/", size=14, muted=True, mono=True))
    b.append(box(98, 182, 110, 36, "", fill="plain"))
    b.append(text(153, 200, "a/b%2Fk", size=14, anchor="middle", mono=True))
    b.append(arrow([(208, 192), (300, 184)]))
    b.append(arrow([(208, 208), (300, 228)], dash=True))
    b.append(box(300, 168, 210, 32, "refused: 400 bad_request", fill="bad", size=12))
    b.append(text(522, 184, "what we will do", size=11, muted=True))
    b.append(box(300, 212, 210, 32, "pocket a/b, record k", fill="none", size=12, dash=True))
    b.append(text(522, 228, "decoded first: the wrong pocket", size=11, muted=True))
    return svg(
        760, 258,
        "How a record name is split",
        "In PUT /records/my-bucket/2026/invoices/receipt.pdf the last literal slash separates the pocket key, "
        "my-bucket/2026/invoices, from the record key, receipt.pdf. An encoded slash, as in "
        "/records/a/b%2Fk, is refused with 400 bad_request. Decoding first would have split it into pocket "
        "a/b and record k, the wrong pocket.",
        b,
    )


def trace_context():
    """Decision 0033: trace context travels beside the payload, as one unit."""
    b = [box(16, 66, 120, 52, "publisher's\norigin span", fill="info", bold=True)]
    b.append(box(624, 66, 120, 52, "consumer's\nprocess span", fill="info", bold=True))
    b += [frame(222, 48, 316, 88), text(380, 34, "the queue keeps one opaque unit per version", bold=True, anchor="middle")]
    b.append(box(238, 70, 130, 44, "payload bytes"))
    b.append(box(376, 70, 146, 44, "trace_context", fill="ok"))
    b.append(arrow([(136, 92), (222, 92)]))
    b.append(text(179, 80, "publish", size=12, anchor="middle"))
    b.append(arrow([(538, 92), (624, 92)]))
    b.append(text(581, 80, "pull", size=12, anchor="middle"))
    b.append(text(380, 152, "checked for JSON shape, length and safe ASCII, never for W3C syntax",
                  size=11, muted=True, anchor="middle"))
    b.append(arrow([(684, 118), (684, 186), (76, 186), (76, 118)], accent=True, dash=True))
    b.append(text(380, 174, "a span link, never a parent", size=12, anchor="middle"))
    b.append(text(380, 204, "If extraction fails there is no origin: the consumer never uses its own current span instead.",
                  size=11, muted=True, anchor="middle"))
    return svg(
        760, 222,
        "Trace context travels beside the payload",
        "A publisher sends its origin span's trace context with a version. The queue keeps the payload bytes "
        "and the trace context as one opaque unit, checked for JSON shape, length and safe ASCII but never for "
        "W3C syntax. A pull returns it unchanged. The consumer's process span refers back to the origin with a "
        "span link, never as a parent. If extraction fails there is no origin, and the consumer never uses its "
        "own current span instead.",
        b,
    )


def claim_order():
    """Decision 0038: the order pulls claim pockets, with the switch off and on."""
    b = [text(250, 20, "claimed first", size=11, muted=True)]
    b.append(arrow([(250, 36), (744, 36)]))
    b.append(text(744, 20, "claimed last", size=11, muted=True, anchor="end"))
    old = [("A · 11", "plain"), ("B · 12", "plain"), ("C · 13", "plain")]
    n1, n2 = ("new 1 · 14", "ok"), ("new 2 · 15", "ok")
    rows = [
        ("new_pocket_first = false", "position alone decides", [*old, n1, n2]),
        ("new_pocket_first = true", "new pockets go first, oldest first", [n1, n2, *old]),
        ("then new 1 is released", "records left: fresh position, at the back", [n2, *old, ("new 1 · 16", "plain")]),
        ("or new 1's lease lapses", "keeps its standing until it parks", [n1, n2, *old]),
    ]
    for r, (label, note, cells) in enumerate(rows):
        y = 54 + r * 52
        b.append(text(16, y + 11, label, size=12, bold=True))
        b.append(text(16, y + 28, note, size=11, muted=True))
        for i, (cell, fill) in enumerate(cells):
            b.append(box(250 + i * 100, y, 94, 36, cell, fill=fill, size=12))
    b.append(text(16, 274, "Each box is a queued pocket and its position. While new pockets keep arriving, "
                  "A, B and C can wait without a bound.", size=11, muted=True))
    return svg(
        760, 290,
        "The order pulls claim pockets",
        "Five queued pockets: A, B and C at positions 11 to 13, then new pockets 1 and 2 at 14 and 15. With "
        "new_pocket_first false, position alone decides: A, B, C, new 1, new 2. With it true, new pockets go "
        "first, oldest first: new 1, new 2, A, B, C. If new 1 is then released with records left it takes a "
        "fresh position, 16, at the back. If its lease lapses it keeps its standing at the front until it "
        "parks. While new pockets keep arriving, A, B and C can wait without a bound.",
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


def _arrowhead(x1, y1, x2, y2, length=8, half=4.5, cls="head", style_attr=""):
    angle = math.atan2(y2 - y1, x2 - x1)
    p1 = (
        x2 - length * math.cos(angle) + half * math.sin(angle),
        y2 - length * math.sin(angle) - half * math.cos(angle),
    )
    p2 = (
        x2 - length * math.cos(angle) - half * math.sin(angle),
        y2 - length * math.sin(angle) + half * math.cos(angle),
    )
    extra = f' style="{style_attr}"' if style_attr else ""
    return f'<polygon points="{x2:g},{y2:g} {p1[0]:.1f},{p1[1]:.1f} {p2[0]:.1f},{p2[1]:.1f}" class="{cls}"{extra}/>'


def _double_arrow(points, accent=False, muted=False, length=8, half=4.5):
    path = " ".join(("L" if i else "M") + f"{x:g} {y:g}" for i, (x, y) in enumerate(points))
    cls = "edge accent" if accent else "edge"
    head_cls = "head accent" if accent else "head"
    edge_style = "stroke: var(--muted); stroke-width: 1.1" if muted else ""
    head_style = "fill: var(--muted)" if muted else ""
    extra = f' style="{edge_style}"' if edge_style else ""
    return "\n".join([
        f'<path d="{path}" class="{cls}"{extra}/>',
        _arrowhead(*points[-2], *points[-1], length=length, half=half, cls=head_cls, style_attr=head_style),
        _arrowhead(*points[1], *points[0], length=length, half=half, cls=head_cls, style_attr=head_style),
    ])


def handbook_queue():
    """Overview of the queue: pockets, records, leases, idle/parked, and shed stores."""
    b = [text(16, 22, "One queue: pockets, records and leases", size=15, bold=True)]

    # Top row: consumer and publisher
    b.append(box(28, 46, 120, 34, "Consumer c1", fill="info", size=13, bold=True))
    b.append(_double_arrow([(88, 80), (88, 150)], accent=True))
    b.append(text(98, 98, "lease: one consumer, one pocket", size=12))

    b.append(box(444, 46, 102, 34, "Publisher", fill="plain", size=13, bold=True))
    b.append(arrow([(495, 80), (495, 116)]))
    b.append(text(507, 98, "publish: key, rank, payload", size=12))

    # Main pocket order container (uses house frame() helper)
    b.append(frame(16, 116, 602, 208))
    b.append(text(104, 134, "Pocket order, front first", size=13, bold=True))
    b.append(text(606, 134, "records oldest first", size=12, muted=True, anchor="end"))

    # Pocket tenant-a (leased)
    b.append(box(28, 150, 254, 162, fill="none"))
    b.append(box(28, 150, 254, 28, "tenant-a · leased", fill="info", size=13, bold=True))
    b.append('<rect x="28" y="150" width="254" height="162" rx="6" class="edge accent" stroke-width="1.6"/>')
    b.append(box(38, 186, 234, 28, "k1 rank 2 · held", fill="info", size=12, bold=True))
    b.append('<path d="M43 214 L43 239 L48 239" fill="none" class="lane"/>')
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
    b.append('<rect x="632" y="116" width="182" height="208" rx="10" class="box none dash"/>')
    b.append(text(644, 134, "Outside pocket order", size=12, muted=True, bold=True))
    b.append(box(644, 150, 158, 68, fill="none", dash=True))
    b.append(text(723, 174, "tenant-d · idle", size=12, anchor="middle", bold=True))
    b.append(text(723, 194, "no records", size=12, muted=True, anchor="middle"))
    b.append(box(644, 230, 158, 82, fill="warn"))
    b.append(text(723, 250, "tenant-e · parked", size=12, anchor="middle", bold=True))
    b.append(text(723, 278, "set aside after\nrepeated lapses", size=12, muted=True, anchor="middle", middle=True))

    # Bottom stores (full width for visual balance)
    b.append('<rect x="16" y="338" width="798" height="60" rx="10" class="box none"/>')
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
    return svg(830, 412, "One queue: pockets, records and leases", desc, b)


def handbook_record_life():
    """Timeline showing how higher ranks supersede, defer while held, and queue on lease end."""
    b = [text(16, 22, "The newest version of a record wins", size=15, bold=True)]

    # Lane headers and dividers
    b.append(text(16, 68, "Publisher", size=13, bold=True))
    b.append('<line x1="16" y1="114" x2="814" y2="114" class="lane"/>')
    b.append(text(16, 184, "Record k1\nin pachinko", size=13, bold=True, middle=True))
    b.append('<line x1="16" y1="250" x2="814" y2="250" class="lane"/>')
    b.append(text(16, 294, "Consumer c1", size=13, bold=True))

    # Lease-end vertical guide (stops cleanly at the bottom of the record bars)
    b.append('<line x1="652" y1="122" x2="652" y2="232" class="lane" stroke-dasharray="4 4"/>')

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
    return svg(830, 326, "The newest version of a record wins", desc, b)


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

    b.append('<line x1="16" y1="154" x2="814" y2="154" class="lane"/>')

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

    b.append(_double_arrow([(x_sig + 6, 65), (x_mid - 6, 65)], muted=True, length=6, half=3.5))
    b.append(text(x_sig + 4 + win_w / 2, 80, "Window 1: --shutdown-grace-ms", size=12, anchor="middle", bold=True))
    b.append(text(x_sig + 4 + win_w / 2, 97, "ends early if no request left", size=12, muted=True, anchor="middle"))

    b.append(_double_arrow([(x_mid + 6, 65), (x_exit - 6, 65)], muted=True, length=6, half=3.5))
    b.append(text(x_mid + 4 + win_w / 2, 80, "Window 2: --shutdown-grace-ms", size=12, anchor="middle", bold=True))
    b.append(text(x_mid + 4 + win_w / 2, 97, "drain remaining tasks", size=12, muted=True, anchor="middle"))

    # Lane labels and baselines (ending at Process exits for lanes 1-4)
    lane_names = (
        ("GET /readyz", 128, x_exit, True),
        ("New connections", 168, x_exit, False),
        ("Requests in flight", 208, x_exit, False),
        ("Queue", 248, x_exit, False),
        ("Remaining tasks", 288, x_exit + 6, False),
    )
    for name, cy, x_end, is_mono in lane_names:
        b.append(text(16, cy, name, size=13, bold=True, mono=is_mono))
        b.append(f'<line x1="{x_serve}" y1="{cy}" x2="{x_end}" y2="{cy}" class="lane"/>')

    # Vertical timeline guides behind the state bars
    b.append(f'<line x1="{x_sig}" y1="60" x2="{x_sig}" y2="312" class="edge accent dash"/>')
    b.append(f'<line x1="{x_mid}" y1="60" x2="{x_mid}" y2="312" class="lane" stroke-dasharray="4 4"/>')
    b.append(f'<line x1="{x_exit}" y1="60" x2="{x_exit}" y2="312" class="edge"/>')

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
    return svg(830, 350, "Shutdown, step by step", desc, b)


def handbook_worktrees():
    """What each worktree holds for itself, and what every worktree shares."""
    b = [text(16, 22, "What a worktree has of its own", size=15, bold=True)]

    own = (
        (".pixi", "tools, Python and prek"),
        (".tools/bin", "allium, rustqual, cargo-release"),
        ("target", "build output"),
    )
    for x, name in ((16, "Primary checkout"), (424, "Secondary worktree")):
        b.append(frame(x, 42, 390, 150))
        b.append(text(x + 14, 62, name, size=13, bold=True))
        for i, (path, holds) in enumerate(own):
            y = 78 + i * 36
            b.append(box(x + 14, y, 362, 30, fill="info"))
            b.append(text(x + 26, y + 15, path, size=12, bold=True, mono=True))
            b.append(text(x + 122, y + 15, holds, size=12, muted=True))

    b.append('<rect x="16" y="264" width="798" height="92" rx="10" class="box none dash"/>')
    # Both use the shared hooks; only the primary checkout writes them.
    b.append(arrow([(110, 192), (110, 276)], accent=True))
    b.append(text(120, 218, "just install-hooks", size=12, mono=True))
    b.append(text(120, 236, "writes the hook", size=12, muted=True))
    b.append(arrow([(330, 276), (330, 254), (520, 254), (520, 192)], dash=True))
    b.append(text(530, 218, "each commit runs the shared hook,", size=12, muted=True))
    b.append(text(530, 236, "from any worktree", size=12, muted=True))

    b.append(box(30, 276, 370, 40, fill="warn"))
    b.append(text(42, 296, ".git/hooks", size=12, bold=True, mono=True))
    b.append(text(138, 296, "one pre-commit hook", size=12, muted=True))
    b.append(box(430, 276, 370, 40, "rustup toolchains, Cargo and prek caches", size=12))
    b.append(text(415, 338, "Shared by every worktree", size=12, muted=True, anchor="middle", bold=True))

    desc = (
        "Two boxes, the primary checkout and a secondary worktree. Each has its own .pixi with the "
        "tools, Python and prek, its own .tools/bin with allium, rustqual and cargo-release, and its "
        "own target. Below, shared by every worktree: one pre-commit hook in .git/hooks, which just "
        "install-hooks writes from the primary checkout and which each commit runs from any worktree, "
        "and the user's rustup toolchains, Cargo cache and prek cache."
    )
    return svg(830, 370, "What a worktree has of its own", desc, b)


DECISION_DIAGRAMS = {
    "0003/effects-boundary.svg": effects_boundary,
    "0019/owner-task.svg": owner_task,
    "0019/late-action.svg": late_action,
    "0020/defect.svg": defect,
    "0020/held-record.svg": held_record,
    "0020/lease-end.svg": lease_end,
    "0020/positions.svg": positions,
    "0023/pocket-states.svg": pocket_states,
    "0025/lease-id.svg": lease_id,
    "0026/clock.svg": clock_reading,
    "0030/name-split.svg": name_split,
    "0033/trace-context.svg": trace_context,
    "0038/claim-order.svg": claim_order,
}

HANDBOOK_DIAGRAMS = {
    DOCS / "project" / "terminology" / "queue.svg": handbook_queue,
    DOCS / "project" / "terminology" / "record-life.svg": handbook_record_life,
    DOCS / "explanation" / "tick-order" / "one-tick.svg": handbook_one_tick,
    DOCS / "reference" / "http-api" / "shutdown.svg": handbook_shutdown,
    DOCS / "how-to" / "develop-locally" / "worktrees.svg": handbook_worktrees,
}


def diagrams():
    for name, draw in DECISION_DIAGRAMS.items():
        yield DECISIONS / name, draw()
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
