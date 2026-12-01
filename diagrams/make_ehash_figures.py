#!/usr/bin/env python3
"""Generate the ehash interop figures.

Two figures, both derived from facts checked against the repositories rather
than asserted:

  1. Where the unit stops — the ehash token path from a mining epoch to a
     priced session, showing the three points at which the Go module currently
     cannot name the unit.
  2. The test ladder — what has to be proven, in order, before "both support
     ehash" means anything, and which repo each rung lives in.

Colours and type match the other figures on this site.
"""

from pathlib import Path
import math

OUT = Path(__file__).resolve().parent.parent / "assets"
OUT.mkdir(parents=True, exist_ok=True)

FONT = "system-ui, -apple-system, 'Segoe UI', Roboto, 'DejaVu Sans', Arial, sans-serif"
INK = "#14181f"
MUTED = "#4b5563"
BG = "#fdfcf9"
ORANGE = "#f7931a"
GREEN = "#15803d"
GREEN_BG = "#ecfdf3"
RED = "#b91c1c"
RED_BG = "#fef2f2"
AMBER = "#b45309"
AMBER_BG = "#fffbeb"
PURPLE = "#6d28d9"
RULE = "#d6d3cd"


def head(w, h, title, desc):
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" '
        f'viewBox="0 0 {w} {h}" role="img" aria-labelledby="t d" '
        f'font-family="{FONT}">\n'
        f'<title id="t">{title}</title>\n<desc id="d">{desc}</desc>\n'
        f'<defs><marker id="ah" viewBox="0 0 10 10" refX="9" refY="5" '
        f'markerWidth="7" markerHeight="7" orient="auto-start-reverse">'
        f'<path d="M0,0 L10,5 L0,10 z" fill="{MUTED}"/></marker></defs>\n'
        f'<rect width="{w}" height="{h}" fill="{BG}"/>\n'
    )


def txt(x, y, s, size=12.5, weight=400, fill=INK, anchor="start", extra=""):
    return (
        f'<text x="{x}" y="{y}" font-size="{size}" font-weight="{weight}" '
        f'text-anchor="{anchor}" fill="{fill}"{extra}>{s}</text>\n'
    )


def wrap(s, width):
    """Greedy wrap at approximately `width` characters."""
    words, lines, cur = s.split(), [], ""
    for w in words:
        trial = f"{cur} {w}".strip()
        if len(trial) <= width:
            cur = trial
        else:
            lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines


# ---------------------------------------------------------------- figure one

def figure_unit_path():
    W, H = 900, 900
    s = head(
        W, H,
        "Where the unit stops",
        "An ehash token travelling from a Hashpool mining epoch to a priced "
        "TollGate session. The unit is nameable, priced and advertised; the "
        "wallet cannot yet credit it, so the session is still never granted.",
    )
    s += txt(36, 48, "Where the unit stops", 20, 700)
    s += txt(36, 71, "An ehash token's unit is 94 characters, not \u201csat\u201d. Every stage that "
                     "assumes sat breaks on it.", 12, 400, MUTED)

    stages = [
        ("Hashpool mints", "unit = hash_0219004a\u2026_1883276439067173",
         "NUT-04 declares one method per epoch. The unit IS the epoch.", GREEN, GREEN_BG),
        ("Token on the wire", "cashuB\u2026 with u = hash_\u2026",
         "TokenV4.Unit is a plain string. Decoding accepts any unit.", GREEN, GREEN_BG),
        ("Gateway decodes", "unit named",
         "Token.Unit() reports the epoch string verbatim, on all three adapters.", GREEN, GREEN_BG),
        ("Unit check", "decides, and refuses honestly",
         "A unit the gateway cannot price is refused with its name, not mispriced.", GREEN, GREEN_BG),
        ("Advertisement", "epoch unit on the wire",
         "The price tag carries the mint's own unit; the ESP32 does the same.", GREEN, GREEN_BG),
        ("Crediting the token", "impossible today",
         "Default gonuts backend remains sat-only; custom receive is unproven.", RED, RED_BG),
        ("Session granted", "still never reached",
         "Nothing can be credited, so no session follows \u2014 gonuts #51 is the keystone.", MUTED, "#f3f4f6"),
    ]

    y = 108
    box_h = 74
    for i, (name, detail, why, colour, bg) in enumerate(stages):
        s += f'<rect x="36" y="{y}" width="560" height="{box_h}" rx="10" fill="{bg}" stroke="{colour}" stroke-width="1.6"/>\n'
        s += txt(52, y + 26, name, 13.5, 700, colour)
        s += txt(52, y + 46, f"<tspan font-family=\"ui-monospace, 'DejaVu Sans Mono', monospace\" font-size=\"11.5\">{detail}</tspan>", 11.5, 400, INK)
        s += txt(52, y + 64, why, 11.5, 400, MUTED)
        if i < len(stages) - 1:
            s += f'<line x1="316" y1="{y + box_h}" x2="316" y2="{y + box_h + 18}" stroke="{MUTED}" stroke-width="1.4" marker-end="url(#ah)"/>\n'
        y += box_h + 18

    # right-hand annotation panel
    px = 620
    s += f'<line x1="612" y1="108" x2="612" y2="{y - 18}" stroke="{RULE}" stroke-width="1"/>\n'
    s += txt(px, 128, "The gap, in one line", 12, 700, INK)
    for i, line in enumerate(wrap(
        "Decode and pricing are not receipt. An advertisement match does not "
        "prove a token was swapped, persisted or credited as access.", 34)):
        s += txt(px, 150 + i * 17, line, 11.5, 400, MUTED)

    s += txt(px, 262, "Why \u201cjust treat it as sat\u201d fails", 12, 700, INK)
    for i, line in enumerate(wrap(
        "An ehash token is a claim on mining rewards for one epoch. It carries "
        "no satoshi value at a fixed rate, so dividing it by a sat price invents "
        "a price the mint never agreed to. The gateway would sell access for "
        "money it cannot convert.", 34)):
        s += txt(px, 284 + i * 17, line, 11.5, 400, MUTED)

    s += txt(px, 430, "What has to change", 12, 700, INK)
    changes = [
        "Integrate the unit-aware wallet",
        "Prove swap and persistent credit",
        "Test payment in both directions",
        "Flash and verify on identified hardware",
    ]
    cy = 454
    for c in changes:
        s += txt(px, cy, "\u2022", 12, 700, ORANGE)
        for j, line in enumerate(wrap(c, 33)):
            s += txt(px + 12, cy + j * 15, line, 11.5, 400, MUTED)
        cy += 15 * len(wrap(c, 33)) + 6

    s += txt(36, H - 22,
             "Unit string read live from mint.hashpool.dev/v1/info \u00b7 interface and "
             "arithmetic read from tollgate-module-basic-go@origin/main",
             10.5, 400, MUTED)
    s += "</svg>\n"
    (OUT / "ehash-unit-path.svg").write_text(s)
    return s


# ---------------------------------------------------------------- figure two

def figure_test_ladder():
    W, H = 860, 700
    s = head(
        W, H,
        "The test ladder",
        "Five rungs from \u201ca unit string exists\u201d to \u201ca miner paid for its own "
        "internet on hardware\u201d. Each rung names the repo that has to prove it, "
        "and what evidence counts.",
    )
    s += txt(36, 48, "The test ladder", 20, 700)
    s += txt(36, 71, "Each rung is only meaningful once the one below it is green. "
                     "Hardware last, because hardware proves nothing about a unit.", 12, 400, MUTED)

    rungs = [
        ("4", "Hardware", "installer + PRTA",
         "A flashed ESP32 and a flashed bitaxe, on the bench, buying and earning "
         "through a live Go gateway.", "bench transcript, ledger balances", PURPLE, "#f5f3ff"),
        ("3", "Interop over the wire", "PRTA",
         "Compiled ESP32 builder compared to a running gateway's advertisement, "
         "field by field. Payment in either direction is NOT yet covered.",
         "pytest lane, live HTTP", ORANGE, AMBER_BG),
        ("2", "Unit agreement", "esp32 + module-basic-go",
         "Both sides advertise and accept the same unit string, including a "
         "foreign one. No silent coercion to sat.", "contract test on both trees", AMBER, AMBER_BG),
        ("1", "Pricing refuses honestly", "module-basic-go",
         "A unit the gateway cannot price is refused with a reason, not sold at "
         "an invented rate.", "unit test, mutation-checked", GREEN, GREEN_BG),
        ("0", "The unit is nameable", "module-basic-go",
         "Token.Unit() reports the token's own spelling, verbatim, for v3 and v4.",
         "unit test, RED first", GREEN, GREEN_BG),
    ]

    y = 108
    for num, name, repo, what, evidence, colour, bg in rungs:
        h = 92
        s += f'<rect x="36" y="{y}" width="788" height="{h}" rx="10" fill="{bg}" stroke="{colour}" stroke-width="1.6"/>\n'
        s += f'<circle cx="68" cy="{y + 30}" r="15" fill="{colour}"/>\n'
        s += txt(68, y + 35, num, 14, 700, "#ffffff", "middle")
        s += txt(96, y + 26, name, 13.5, 700, INK)
        s += txt(96, y + 46, repo, 11.5, 600, colour)
        for i, line in enumerate(wrap(what, 96)):
            s += txt(96, y + 66 + i * 15, line, 11.5, 400, MUTED)
        s += txt(700, y + 26, "evidence", 10.5, 700, MUTED)
        for i, line in enumerate(wrap(evidence, 26)):
            s += txt(700, y + 44 + i * 14, line.split("\n")[0], 10.5, 400, MUTED)
        y += h + 10

    s += txt(36, H - 40, "Rungs 0 and 1 hold on main and are pinned by tests. Rung 2 "
                         "landed as #1282 / #359; rung 3 advertisements now compare live.",
             11, 400, MUTED)
    s += txt(36, H - 22, "Firmware build verified. Payment exchange and physical bench "
                         "acceptance are still unproven.", 11, 400, MUTED)
    s += "</svg>\n"
    (OUT / "ehash-test-ladder.svg").write_text(s)
    return s


if __name__ == "__main__":
    figure_unit_path()
    figure_test_ladder()
    for f in sorted(OUT.glob("ehash-*.svg")):
        print(f.name, f.stat().st_size)
