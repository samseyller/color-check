"""Build an offline, self-contained HTML comparison. See docs/comparisons.md.

Use cropped PNG views by default. --include-full-screens permits entire images.
"""
import argparse
import base64
import hashlib
import os
import re
import sys
from html import escape
from pathlib import Path

sys.dont_write_bytecode = True
from color_diff import CVD
from report_inputs import Crops, read_spec, validate

CSS = """
:root{color-scheme:light dark;--bg:light-dark(#fff,#14171b);--ink:light-dark(#17191c,#eceef1);--soft:light-dark(#525963,#b0b7c0);--line:light-dark(#cfd3d9,#363c45)}
*{box-sizing:border-box;min-width:0}
body{margin:0;overflow-wrap:anywhere;background:var(--bg);color:var(--ink);font:16px/1.55 "Segoe UI",system-ui,sans-serif;overflow-x:clip}
header{background:#14171b;color:#fff;padding:36px 0 32px;border-bottom:1px solid var(--line)}
.w{max-width:1320px;margin:auto;padding:0 20px}
h1{font-size:clamp(30px,4.5vw,44px);line-height:1.1;font-weight:800;margin:0 0 12px;text-wrap:balance}
h2{font-size:26px;line-height:1.2;font-weight:800;margin:0 0 6px;display:flex;gap:12px;align-items:baseline;flex-wrap:wrap}
h2 .n{flex:none;min-width:36px;height:36px;padding:0 8px;border-radius:18px;background:var(--ink);color:var(--bg);display:inline-grid;place-items:center;font-size:19px}
h2 .o{font-size:13px;font-weight:600;border:1px solid var(--soft);border-radius:12px;padding:1px 10px;color:var(--soft)}
h3{font-size:15px;margin:24px 0 8px}
p{max-width:75ch;margin:0 0 14px}header p{color:#cdd3da}.soft{color:var(--soft)}
section{padding:38px 0;border-top:1px solid var(--line)}section:first-child{border:0}
svg.shot{display:block;width:100%;height:auto}
.wipe{position:relative;border-radius:10px;overflow:hidden;--x:50%;cursor:ew-resize;touch-action:pan-y;user-select:none}
.wipe[hidden]{display:none}.wipe .top{position:absolute;inset:0;clip-path:inset(0 0 0 var(--x))}
.wipe i{position:absolute;top:0;bottom:0;left:var(--x);width:3px;margin-left:-1px;background:#e5248c}
.ends{display:flex;justify-content:space-between;font-weight:600;margin:10px 0 0}
input[type=range]{width:100%;height:40px;margin:0;accent-color:#6db1ff;cursor:ew-resize}
.tabs{display:flex;flex-wrap:wrap;gap:8px;margin:0 0 14px}
.tabs button{font:inherit;font-weight:600;color:#fff;background:none;border:1px solid #76808c;border-radius:8px;padding:5px 16px;cursor:pointer}
.tabs button[aria-pressed=true]{background:#fff;color:#14171b}
:focus-visible{outline:3px solid #6db1ff;outline-offset:2px}
.pair{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,460px),1fr));gap:20px}
.pair.wide{grid-template-columns:minmax(0,1fr)}.pair.small{grid-template-columns:repeat(2,minmax(0,380px))}
figure{margin:0}figcaption{font-weight:600;font-size:14px;margin-bottom:5px}
figure .shot{border:1px solid var(--line);border-radius:8px}
ul.colors{list-style:none;padding:0;margin:0 0 6px}ul.colors li{margin:5px 0}
b.s{display:inline-block;width:16px;height:16px;border-radius:4px;border:1px solid var(--line);vertical-align:-2px;margin-right:5px}
code{font:.92em "Cascadia Mono",Consolas,monospace;white-space:normal}
.scroll{overflow-x:auto}table{border-collapse:collapse;width:100%;min-width:640px;overflow-wrap:normal}th,td{text-align:left;padding:9px 14px 9px 0;border-bottom:1px solid var(--line);vertical-align:top}
@media(max-width:600px){table{font-size:13px}.pair.small{gap:10px}}
"""
JS = """
const pos=document.getElementById('pos'),wipes=[...document.querySelectorAll('.wipe')];
const move=()=>wipes.forEach(w=>w.style.setProperty('--x',pos.value+'%'));
pos?.addEventListener('input',move);
for(const w of wipes){
  const drag=e=>{const b=w.getBoundingClientRect();pos.value=100*(e.clientX-b.left)/b.width;move()};
  w.addEventListener('pointerdown',e=>{w.setPointerCapture(e.pointerId);drag(e)});
  w.addEventListener('pointermove',e=>{if(e.buttons&1)drag(e)});
}
const tabs=[...document.querySelectorAll('.tabs button')];
tabs.forEach((t,i)=>t.addEventListener('click',()=>{
  tabs.forEach((o,k)=>o.setAttribute('aria-pressed',k===i));wipes.forEach((w,k)=>w.hidden=k!==i)}));
"""


class Images(Crops):
    def pair(self, item):
        before, after = [self.add(item[side], item.get("crop")) for side in ("before", "after")]
        if before[1] != after[1]:
            raise ValueError("before and after must have matching source dimensions")
        kind = item.get("simulate")
        look = f' style="filter:url(#{kind})"' if kind else ""
        label = item["label"] + (f", simulated {kind} color blindness" if kind else "")

        def shot(image, side):
            ident, _, (w, h), _ = image
            return (f'<svg class="shot" viewBox="0 0 {w} {h}" role="img" '
                    f'aria-label="{escape(label)}, {side}"{look}><use href="#{ident}"/></svg>')

        return shot(before, "before"), shot(after, "after")

    def defs(self):
        out = "".join(f'<image id="{i}" width="{w}" height="{h}" '
                      f'href="data:image/png;base64,{base64.b64encode(data).decode("ascii")}"/>'
                      for i, _, (w, h), data in self.regions.values())
        for kind, rows in CVD.items():
            values = " ".join(" ".join(map(str, row)) + " 0 0" for row in rows) + " 0 0 0 1 0"
            out += f'<filter id="{kind}" color-interpolation-filters="linearRGB"><feColorMatrix values="{values}"/></filter>'
        return f'<svg width="0" height="0" style="position:absolute" aria-hidden="true"><defs>{out}</defs></svg>'


def swatch(value):
    dot = f'<b class="s" style="background:{value}"></b>' if re.fullmatch(r"#[0-9a-fA-F]{3}([0-9a-fA-F]{3})?", value) else ""
    return f"{dot}<code>{escape(value)}</code>"


def score(c):
    target = f' <span class="soft">(target {escape(str(c["target"]))})</span>' if "target" in c else ""
    return f'{escape(str(c["old"]))} → <strong>{escape(str(c["new"]))}</strong>{target}'


def slider(images, screens):
    if not screens:
        return ""
    tabs = ""
    if len(screens) > 1:
        tabs = '<div class="tabs">' + "".join(
            f'<button type="button" aria-pressed="{str(not i).lower()}">{escape(s["label"])}</button>'
            for i, s in enumerate(screens)) + "</div>"
    wipes = []
    for i, screen in enumerate(screens):
        before, after = images.pair(screen)
        wipes.append(f'<div class="wipe"{" hidden" if i else ""}>{before}'
                     f'<div class="top">{after}</div><i></i></div>')
    return f"""{tabs}{"".join(wipes)}
<div class="ends"><span>Before</span><span>After</span></div>
<input type="range" id="pos" min="0" max="100" step="1" value="50" aria-label="Move the divider between before and after">
<p>Drag the divider or use the arrow keys on the slider.</p>"""


def build(spec, folder, *, include_full_screens=False):
    validate(spec, include_full_screens)
    images = Images(folder, include_full_screens)
    controls = slider(images, spec.get("screens", []))
    fixes = spec["fixes"]
    body, rows = "", ""
    for f in fixes:
        colors, views = "", ""
        for c in f["colors"]:
            change = f'{swatch(c["before"])} → {swatch(c["after"])}'
            colors += f'<li>{escape(c["where"])}: {change}. {escape(c["measure"])}: {score(c)}</li>'
            rows += (f'<tr><td>{f["number"]}</td><td>{escape(c["where"])}</td><td>{swatch(c["before"])}</td>'
                     f'<td>{swatch(c["after"])}</td><td>{escape(c["measure"])}</td><td>{score(c)}</td></tr>')
        for v in f["views"]:
            kind = v.get("simulate")
            label = v["label"] + (f", simulated {kind} color blindness" if kind else "")
            pair = "".join(f"<figure><figcaption>{side}</figcaption>{shot}</figure>"
                           for side, shot in zip(("Before", "After"), images.pair(v)))
            views += f'<h3>{escape(label)}</h3><div class="pair {escape(v.get("layout", ""))}">{pair}</div>'
        optional = '<span class="o">Optional</span>' if f.get("optional") else ""
        body += (f'<section id="fix-{f["number"]}"><h2><span class="n">{f["number"]}</span>{escape(f["title"])}{optional}</h2>'
                 f'<p class="soft">{escape(f["text"])}</p><ul class="colors">{colors}</ul>{views}</section>')
    title = escape(spec["title"])
    digest = base64.b64encode(hashlib.sha256(JS.encode("utf-8")).digest()).decode("ascii")
    policy = ("default-src 'none'; img-src data:; style-src 'unsafe-inline'; "
              f"script-src 'sha256-{digest}'; base-uri 'none'; form-action 'none'")
    table = f"""<section><h2 id="summary">Every change</h2>
<div class="scroll" tabindex="0" role="region" aria-labelledby="summary"><table>
<thead><tr><th>Fix</th><th>Where</th><th>Before</th><th>After</th><th>Measure</th><th>Result</th></tr></thead>
<tbody>{rows}</tbody></table></div></section>""" if rows else ""
    return f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<meta http-equiv="Content-Security-Policy" content="{policy}">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{title}</title><style>{CSS}</style></head><body>{images.defs()}
<header><div class="w"><h1>{title}</h1><p>{escape(spec["intro"])}</p>{controls}</div></header>
<main class="w">{body}{table}</main><script>{JS}</script></body></html>"""


def main():
    sys.stdout.reconfigure(encoding="utf-8")  # Captured output on Windows defaults to a legacy code page.
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("spec", type=Path, help="UTF-8 JSON report specification")
    parser.add_argument("--out", type=Path, required=True, help="new .html file in a private directory")
    parser.add_argument("--include-full-screens", action="store_true",
                        help="permit uncropped images in all views after reviewing the entire input")
    args = parser.parse_args()
    try:
        if args.out.suffix.lower() != ".html":
            raise ValueError("--out must end in .html")
        if args.spec.is_symlink():
            raise ValueError("use a local JSON file, not a symlink")
        spec = args.spec.resolve(strict=True)
        page = build(read_spec(spec), spec.parent, include_full_screens=args.include_full_screens)
        # Also protect reports saved outside a private directory on POSIX.
        with open(args.out, "x", encoding="utf-8", newline="\n",
                  opener=lambda path, flags: os.open(path, flags, 0o600)) as output:
            output.write(page)
    except FileExistsError:
        parser.error("output already exists, choose a new --out path")
    except (OSError, ValueError, RecursionError, RuntimeError) as exc:
        parser.error(str(exc))
    print(args.out.resolve())


if __name__ == "__main__":
    main()
