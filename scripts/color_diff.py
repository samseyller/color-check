"""Compare UI colors for normal vision, color blindness and contrast. Standard library only.

python color_diff.py --bg "#ffffff" busy=#2f6fde waiting=#b97a00 [--text] [--json]
"""
import argparse
import itertools
import json
import math
import re
import sys

NORMAL_MIN, CVD_MIN = 15.0, 8.0          # OKLab distance x100
# Machado, Oliveira & Fernandes (2009), severity 1.0, applied to linear RGB
CVD = {
    "protan": ((0.152286, 1.052583, -0.204868), (0.114503, 0.786281, 0.099216), (-0.003882, -0.048116, 1.051998)),
    "deutan": ((0.367322, 0.860646, -0.227968), (0.280085, 0.672501, 0.047413), (-0.011820, 0.042940, 0.968881)),
    "tritan": ((1.255528, -0.076749, -0.178779), (-0.078411, 0.930809, 0.147602), (0.004733, 0.691367, 0.303900)),
}


def linear(hex_color):
    channels = [int(hex_color[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    return [c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in channels]


def simulate(rgb, kind):
    return [min(1.0, max(0.0, sum(m * c for m, c in zip(row, rgb)))) for row in CVD[kind]]


def oklab(rgb):
    r, g, b = rgb
    l = (0.4122214708 * r + 0.5363325363 * g + 0.0514459929 * b) ** (1 / 3)
    m = (0.2119034982 * r + 0.6806995451 * g + 0.1073969566 * b) ** (1 / 3)
    s = (0.0883024619 * r + 0.2817188376 * g + 0.6299787005 * b) ** (1 / 3)
    return (0.2104542553 * l + 0.7936177850 * m - 0.0040720468 * s,
            1.9779984951 * l - 2.4285922050 * m + 0.4505937099 * s,
            0.0259040371 * l + 0.7827717662 * m - 0.8086757660 * s)


def distance(a, b, kind=None):
    a, b = linear(a), linear(b)
    if kind:
        a, b = simulate(a, kind), simulate(b, kind)
    return 100 * math.dist(oklab(a), oklab(b))


def contrast(a, b):
    """WCAG 2 contrast ratio."""
    hi, lo = sorted((0.2126 * r + 0.7152 * g + 0.0722 * bl for r, g, bl in (linear(a), linear(b))), reverse=True)
    return (hi + 0.05) / (lo + 0.05)


def parse_hex(value):
    h = value.strip().removeprefix("#")
    if len(h) == 3:
        h = "".join(c * 2 for c in h)
    if not re.fullmatch(r"[0-9a-fA-F]{6}", h):
        raise argparse.ArgumentTypeError(f"not an opaque hex color: {value!r} (blend transparency into the background first)")
    return "#" + h.lower()


def parse_color(value):
    name, _, color = value.rpartition("=")
    if not name.isprintable() and name:
        raise argparse.ArgumentTypeError("color names must be printable")
    color = parse_hex(color)
    return name or color, color


def main():
    sys.stdout.reconfigure(encoding="utf-8")  # Captured output on Windows defaults to a legacy code page.
    ap = argparse.ArgumentParser(description="Compare UI colors for normal vision, color blindness and contrast.")
    ap.add_argument("colors", nargs="+", type=parse_color, metavar="[name=]#hex")
    ap.add_argument("--bg", type=parse_hex, help="background color, for the contrast check")
    usage = ap.add_mutually_exclusive_group()
    usage.add_argument("--text", action="store_true", help="regular text, require 4.5:1")
    usage.add_argument("--large-text", action="store_true", help="large text, require 3:1")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()
    if not args.bg and (args.text or args.large_text or len(args.colors) == 1):
        ap.error("supply --bg for a text check or a single color")

    pairs = []
    for (n1, c1), (n2, c2) in itertools.combinations(args.colors, 2):
        scores = {"normal": distance(c1, c2), **{k: distance(c1, c2, k) for k in CVD}}
        flags = [k for k, v in scores.items() if v < (NORMAL_MIN if k == "normal" else CVD_MIN)]
        pairs.append({"a": n1, "b": n2, **{k: round(v, 1) for k, v in scores.items()}, "flagged": flags})
    pairs.sort(key=lambda p: min(p["normal"] / NORMAL_MIN, *(p[k] / CVD_MIN for k in CVD)))

    need = 4.5 if args.text else 3.0
    contrasts = []
    if args.bg:
        for name, color in args.colors:
            ratio = contrast(color, args.bg)
            contrasts.append({"name": name, "ratio": round(ratio, 2), "flagged": ratio < need})

    if args.json:
        print(json.dumps({"pairs": pairs, "contrast": contrasts}, indent=1))
    else:
        if pairs:
            width = max(len(f"{p['a']} / {p['b']}") for p in pairs)
            print(f"{'pair':<{width}}  normal  protan  deutan  tritan")
            for p in pairs:
                print(f"{p['a'] + ' / ' + p['b']:<{width}}" + "".join(f"  {p[k]:6.1f}" for k in ("normal", *CVD))
                      + ("  FLAG: " + ", ".join(p["flagged"]) if p["flagged"] else "  ok"))
        for c in contrasts:
            print(f"contrast {c['name']} on {args.bg}: {c['ratio']:.2f}:1 " + (f"FLAG: below {need}:1" if c["flagged"] else "ok"))
    return int(any(p["flagged"] for p in pairs) or any(c["flagged"] for c in contrasts))


if __name__ == "__main__":
    sys.exit(main())
