import base64
import copy
import hashlib
import io
import json
import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from PIL import Image, PngImagePlugin

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import compare_page
import report_inputs


def embedded(page):
    return [base64.b64decode(blob, validate=True)
            for blob in re.findall(r'data:image/png;base64,([^"]+)', page)]


class ReportTests(unittest.TestCase):
    def setUp(self):
        sandbox = tempfile.TemporaryDirectory()
        self.addCleanup(sandbox.cleanup)
        self.folder = Path(sandbox.name) / "inputs"
        self.folder.mkdir()
        self.png = self.folder / "source.png"
        metadata = PngImagePlugin.PngInfo()
        metadata.add_text("Note", "PRIVATE")
        image = Image.new("RGBA", (4, 3), (255, 0, 0, 255))
        image.putpixel((1, 1), (0, 0, 255, 255))
        image.putpixel((2, 1), (17, 28, 39, 0))
        image.save(self.png, pnginfo=metadata)
        with self.png.open("ab") as stream:
            stream.write(b"PRIVATE appendix")
        self.view = dict(label="Details", before="source.png", after="source.png", crop=[1, 1, 2, 1])
        self.fix = dict(number=1, title="Change", text="Details", views=[self.view], colors=[])
        self.spec = dict(title="Review", intro="Example", fixes=[self.fix])
        self.source = self.folder / "spec.json"
        self.out = self.folder / "review.html"

    def build(self, **kwargs):
        return compare_page.build(self.spec, self.folder, **kwargs)

    def cli(self, *flags, expected=0):
        result = subprocess.run([sys.executable, "-B", str(ROOT / "scripts" / "compare_page.py"),
                                 str(self.source), "--out", str(self.out), *flags],
                                capture_output=True, text=True)
        self.assertEqual(result.returncode, expected, result)
        self.assertNotIn("Traceback", result.stderr)
        return result

    def test_cropped_pixels_no_metadata_no_trailing_bytes_no_hidden_rgb(self):
        self.spec["screens"] = [self.view.copy()]
        self.fix["views"].append(dict(self.view, simulate="protan"))
        page = self.build()
        self.assertNotIn("source.png", page)
        blob, = embedded(page)
        self.assertNotIn(b"PRIVATE", blob)
        with Image.open(io.BytesIO(blob)) as result:
            self.assertEqual(result.size, (2, 1))
            self.assertEqual(result.info, {})
            self.assertEqual(result.mode, "RGB")
            self.assertEqual(result.getpixel((0, 0)), (0, 0, 255))
            self.assertEqual(result.getpixel((1, 0)), (255, 255, 255))

    def test_different_crops_never_fall_back_to_original(self):
        self.spec["screens"] = [dict(self.view, crop=[1, 1, 1, 1])]
        blobs = embedded(self.build())
        self.assertEqual([Image.open(io.BytesIO(b)).size for b in blobs], [(1, 1), (2, 1)])

    def test_full_frame_needs_explicit_consent_in_slider_and_detail(self):
        for area in ("screen", "detail"):
            for crop in (None, [0, 0, 4, 3]):
                item = self.view.copy()
                if crop:
                    item["crop"] = crop
                else:
                    del item["crop"]
                self.spec["screens"] = [item] if area == "screen" else []
                self.fix["views"] = [item] if area == "detail" else []
                if area == "screen":
                    self.spec["fixes"] = []
                else:
                    self.spec["fixes"] = [self.fix]
                with self.subTest(area=area, crop=crop):
                    with self.assertRaisesRegex(ValueError, "include-full-screens"):
                        self.build()
                    blob, = embedded(self.build(include_full_screens=True))
                    self.assertEqual(Image.open(io.BytesIO(blob)).size, (4, 3))
                    self.assertNotIn(b"PRIVATE", blob)

    def test_unsafe_paths_and_nonfiles(self):
        (self.folder.parent / "other.png").write_bytes(self.png.read_bytes())
        (self.folder / "directory.png").mkdir()
        for name in ("../other.png", r"..\other.png", "child/../source.png", str(self.png),
                     "C:drive.png", r"\\server\file.png", "/foo.png", "file:other.png",
                     "directory.png", "file.jpg", "http://example.org/a.png"):
            with self.subTest(name=name), self.assertRaises(ValueError):
                self.view["before"] = name
                self.build()

    def test_hard_link(self):
        os.link(self.png, self.folder.parent / "alias.png")
        with self.assertRaises(ValueError):
            self.build()

    def test_directory_link(self):
        target = self.folder.parent / "outside"
        target.mkdir()
        (target / "source.png").write_bytes(self.png.read_bytes())
        link = self.folder / "linked"
        try:
            link.symlink_to(target, target_is_directory=True)
        except OSError:
            if sys.platform != "win32":
                raise
            # Windows may require elevation for symlinks. Exercise a real junction instead.
            import _winapi
            _winapi.CreateJunction(str(target), str(link))
        self.assertTrue((link / "source.png").is_file())
        self.view["before"] = "linked/source.png"
        with self.assertRaisesRegex(ValueError, "links or reparse points"):
            self.build()

    def test_invalid_numbers(self):
        for n in (0, -1, 1.5, True, None, "1", "<b>1</b>", []):
            with self.subTest(n=n), self.assertRaises(ValueError):
                self.fix["number"] = n
                self.build()
        self.fix["number"] = 1
        self.spec["fixes"].append(copy.deepcopy(self.fix))
        with self.assertRaises(ValueError):
            self.build()

    def test_invalid_views(self):
        for key, value in (("layout", "other"), ("simulate", "other"), ("simulate", []),
                           ("crop", []), ("crop", None), ("crop", [0, 0, 0, 1]),
                           ("crop", [0, -1, 1, 1]), ("crop", [True, 0, 1, 1]),
                           ("crop", [1.1, 0, 1, 1]), ("crop", [3, 1, 2, 2]), ("cropp", [])):
            with self.subTest(key=key, value=value), self.assertRaises(ValueError):
                self.fix["views"] = [dict(self.view, **{key: value})]
                self.build()

    def test_text_escaping_and_content_policy(self):
        marker = '<b title="sample">&</b>'
        self.spec["title"] = self.view["label"] = self.fix["text"] = marker
        self.fix["colors"] = [dict(where=marker, measure=marker, before=marker, after="#fff",
                                   old=marker, new=10, target=0)]
        page = self.build()
        self.assertNotIn(marker, page)
        self.assertIn("&lt;b title=&quot;sample&quot;&gt;&amp;&lt;/b&gt;", page)
        self.assertIn("default-src 'none'", page)
        script, = re.findall("<script>(.*?)</script>", page, re.S)
        digest = base64.b64encode(hashlib.sha256(script.encode()).digest()).decode()
        self.assertIn(f"script-src 'sha256-{digest}'", page)
        self.assertNotIn('id="pos"', page)

    def test_mismatched_or_invalid_png(self):
        second = self.folder / "second.png"
        self.view["after"] = second.name
        Image.new("RGB", (5, 3)).save(second)
        with self.assertRaisesRegex(ValueError, "matching"):
            self.build()
        second.write_bytes(self.png.read_bytes()[:25])
        with self.assertRaises(ValueError):
            self.build()
        Image.new("RGB", (4, 3)).save(second, save_all=True,
                                     append_images=[Image.new("RGB", (4, 3), "red")])
        with self.assertRaises(ValueError):
            self.build()

    def test_limits(self):
        for key in ("MAX_PIXELS", "MAX_TOTAL_PIXELS", "MAX_PNG", "MAX_ENCODED"):
            with self.subTest(limit=key), patch.object(report_inputs, key, 1), self.assertRaises(ValueError):
                self.build()
        with patch.object(report_inputs, "MAX_SPEC", 1), self.assertRaises(ValueError):
            report_inputs.read_spec(self.png)

    def test_bad_specs_leave_no_report(self):
        for text in ('{"title":', '{"title":"first","title":"second"}', "null", "[]", "{}"):
            self.source.write_text(text, encoding="utf-8")
            self.cli(expected=2)
            self.assertFalse(self.out.exists())

    def test_no_overwrite_and_full_screen_flag(self):
        del self.view["crop"]
        self.source.write_text(json.dumps(self.spec), encoding="utf-8")
        self.cli(expected=2)
        self.assertFalse(self.out.exists())
        self.cli("--include-full-screens")
        if os.name == "posix":
            self.assertEqual(self.out.stat().st_mode & 0o077, 0)
        self.out.write_text("keep", encoding="utf-8")
        self.cli("--include-full-screens", expected=2)
        self.assertEqual(self.out.read_text(encoding="utf-8"), "keep")

    def test_non_ascii_output_path_with_legacy_output_encoding(self):
        self.source.write_text(json.dumps(self.spec), encoding="utf-8")
        out = self.folder / "準備.html"
        result = subprocess.run([sys.executable, "-B", str(ROOT / "scripts" / "compare_page.py"),
                                 str(self.source), "--out", str(out)],
                                capture_output=True, env={**os.environ, "PYTHONIOENCODING": "cp1252"})
        self.assertEqual(result.returncode, 0, result)
        self.assertEqual(result.stdout.decode("utf-8").strip(), str(out.resolve()))
        self.assertTrue(out.is_file())

    def test_published_example(self):
        self.source = ROOT / "examples" / "spec.json"
        self.cli()
        page = self.out.read_text(encoding="utf-8")
        self.assertEqual(len(embedded(page)), 4)
        self.assertIn('id="pos"', page)
        self.assertIn("filter:url(#protan)", page)
