"""Validation and pixel extraction for offline comparison reports."""

import io
import json
import math
import re
import stat
from pathlib import Path

from color_diff import CVD

MIB = 1024 * 1024
MAX_SPEC = MIB
MAX_PNG = 32 * MIB
MAX_PIXELS = 16_777_216
MAX_TOTAL_PIXELS = 100_000_000
MAX_ENCODED = 48 * MIB


def unique_keys(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"duplicate JSON key {key!r}")
        result[key] = value
    return result


def read_spec(path):
    if not path.is_file():
        raise ValueError("spec must be a regular JSON file")
    with path.open("rb") as stream:
        data = stream.read(MAX_SPEC + 1)
    if len(data) > MAX_SPEC:
        raise ValueError("spec exceeds 1 MiB")
    return json.loads(data.decode("utf-8-sig"), object_pairs_hook=unique_keys)


def fields(obj, location, required, optional=()):
    if not isinstance(obj, dict):
        raise ValueError(f"{location} must be an object")
    missing = set(required) - obj.keys()
    unknown = obj.keys() - set(required) - set(optional)
    if missing:
        raise ValueError(f"{location} missing {sorted(missing)}")
    if unknown:
        raise ValueError(f"{location} unknown fields {sorted(unknown)}")


def strings(obj, location, keys):
    for key in keys:
        value = obj[key]
        if not isinstance(value, str) or not value.strip() or "\0" in value:
            raise ValueError(f"{location}.{key} must be nonempty text")
        value.encode("utf-8")  # Reject unpaired surrogates before creating a file.


def items(obj, key, location):
    if not isinstance(obj[key], list):
        raise ValueError(f"{location}.{key} must be an array")
    for i, item in enumerate(obj[key]):
        yield item, f"{location}.{key}[{i}]"


def validate_view(view, location, full, slider=False):
    keys = ("label", "before", "after")
    fields(view, location, keys, ("crop",) if slider else ("crop", "layout", "simulate"))
    strings(view, location, keys)
    if "layout" in view and view["layout"] not in ("wide", "small"):
        raise ValueError(f"{location}.layout must be wide or small")
    if "simulate" in view and view["simulate"] not in tuple(CVD):
        raise ValueError(f"{location}.simulate must be protan, deutan or tritan")
    if "crop" not in view:
        if not full:
            raise ValueError(f"{location} needs a crop. Use --include-full-screens only for reviewed, safe images")
        return
    crop = view["crop"]
    if not isinstance(crop, list) or len(crop) != 4 or any(type(n) is not int for n in crop):
        raise ValueError(f"{location}.crop must be four integers [x, y, width, height]")
    if min(crop[:2]) < 0 or min(crop[2:]) < 1:
        raise ValueError(f"{location}.crop needs nonnegative offsets and positive dimensions")


def validate(spec, full):
    fields(spec, "report", ("title", "intro", "fixes"), ("screens",))
    strings(spec, "report", ("title", "intro"))
    if "screens" in spec:
        for screen, location in items(spec, "screens", "report"):
            validate_view(screen, location, full, slider=True)
    numbers = set()
    for fix, loc in items(spec, "fixes", "report"):
        fields(fix, loc, ("number", "title", "text", "colors", "views"), ("optional",))
        strings(fix, loc, ("title", "text"))
        n = fix["number"]
        if type(n) is not int or n < 1 or n in numbers:
            raise ValueError(f"{loc}.number must be a unique positive integer")
        numbers.add(n)
        if type(fix.get("optional", False)) is not bool:
            raise ValueError(f"{loc}.optional must be a boolean")
        for c, where in items(fix, "colors", loc):
            keys = ("where", "before", "after", "measure")
            fields(c, where, (*keys, "old", "new"), ("target",))
            strings(c, where, keys)
            for key in ("old", "new", "target"):
                if key not in c:
                    continue
                value = c[key]
                if isinstance(value, str):
                    strings(c, where, (key,))
                elif type(value) is not int and not (type(value) is float and math.isfinite(value)):
                    raise ValueError(f"{where}.{key} must be text or a finite number")
        for view, where in items(fix, "views", loc):
            validate_view(view, where, full)
        if not fix["colors"] and not fix["views"]:
            raise ValueError(f"{loc} needs a color change or a view")
    if not numbers and not spec.get("screens"):
        raise ValueError("include at least one fix or slider")


def image_path(folder, name):
    """Reject nonportable path syntax and links before following any path component."""
    parts = re.split(r"[/\\]", name)
    if (not name.lower().endswith(".png") or ":" in name
            or any(not p or p.endswith((" ", ".")) or not p.isprintable()
                   or re.match(r"(?i)^(con|prn|aux|nul|com[0-9¹²³]|lpt[0-9¹²³]|conin\$|conout\$) *(\.|$)", p)
                   for p in parts)):
        raise ValueError("use a relative PNG path without drive names, empty segments or traversal")
    path = folder
    for part in parts:
        path = path / part
        info = path.lstat()
        if stat.S_ISLNK(info.st_mode) or getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT:
            raise ValueError("image paths cannot contain links or reparse points")
    if not stat.S_ISREG(info.st_mode) or info.st_nlink > 1 or not path.resolve().is_relative_to(folder):
        raise ValueError("each image must be a regular file inside the spec directory")
    if info.st_size > MAX_PNG:
        raise ValueError("PNG exceeds 32 MiB")
    return path


class Crops:
    """Decode each distinct requested region once. Only newly encoded pixels leave this class."""

    def __init__(self, folder, full):
        self.folder = Path(folder).resolve(strict=True)
        self.full = full
        self.total_pixels = self.total_bytes = 0
        self.regions = {}

    def add(self, name, crop):
        key = (name, tuple(crop) if crop else None)
        if key not in self.regions:
            path = image_path(self.folder, name)
            size, region, data = self.extract(path, crop)
            self.total_bytes += len(data)
            if self.total_bytes > MAX_ENCODED:
                raise ValueError("report exceeds 48 MiB of PNG data, split it into smaller reports")
            self.regions[key] = (f"img{len(self.regions)}", size, region, data)
        return self.regions[key]

    def extract(self, path, crop):
        try:
            from PIL import Image
        except ImportError as exc:
            raise ValueError("HTML reports need Pillow. Install the skill's requirements.txt") from exc

        try:
            with Image.open(path, formats=["PNG"]) as source:
                width, height = source.size
                self.total_pixels += width * height
                if width * height > MAX_PIXELS or self.total_pixels > MAX_TOTAL_PIXELS:
                    raise ValueError("PNG pixel budget exceeded, reduce input dimensions or split the report")
                if source.get_format_mimetype() != "image/png" or getattr(source, "n_frames", 1) != 1:
                    raise ValueError("use a static PNG")
                x, y, w, h = crop or (0, 0, width, height)
                if x + w > width or y + h > height:
                    raise ValueError(f"crop exceeds the {width}x{height} image bounds")
                if (w, h) == source.size and not self.full:
                    raise ValueError("whole image requires --include-full-screens")
                # A new opaque canvas drops metadata, palettes, trailing bytes and hidden RGB.
                patch = source.crop((x, y, x + w, y + h)).convert("RGBA")
                canvas = Image.new("RGB", (w, h), "white")
                canvas.paste(patch, mask=patch.getchannel("A"))
                out = io.BytesIO()
                canvas.save(out, format="PNG")
                return source.size, (w, h), out.getvalue()
        except (Image.DecompressionBombError, OSError, SyntaxError, EOFError) as exc:
            raise ValueError(f"invalid or oversized static PNG {path.name!r}") from exc
