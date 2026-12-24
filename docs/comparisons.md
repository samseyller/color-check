# Build a comparison report

The renderer turns a JSON description and paired PNGs into one portable HTML file. All CSS, images and slider code are embedded. It never captures your screen or changes your application. You supply the screenshots, written findings and scores.

## Prepare a private workspace

1. Create a new directory accessible only to you, outside the repository. Use a local directory whose contents you control.
2. Capture static, sRGB PNGs at the same size, device scale, scroll position and UI state. Prefer fictional data. Render the background in the app so transparency does not change the colors.
3. Put the images under the same directory as your JSON file. Review all crops, including the slider, plus every line of text. If possible, remove sensitive material before taking screenshots.
4. Run the renderer with the Python environment from the [installation guide](../README.md#try-the-interactive-example). Replace the paths with your own.

```sh
python scripts/compare_page.py "/path/to/private/spec.json" --out "/path/to/private/review.html"
```

Open the printed path in a modern browser. Drag across a screenshot or focus the range control and use the arrow keys. Move the divider all the way to each edge. Check every tab, detail and score before sharing. Treat the file as sensitive until reviewed.

## Smallest example with a slider

This example assumes two PNGs at least 500 × 300 pixels in size. The slider includes only the 400 × 180 rectangle starting at (40, 60).

```json
{
  "title": "Status labels",
  "intro": "The new labels make each state explicit.",
  "screens": [
    {
      "label": "Light theme",
      "before": "before.png",
      "after": "after.png",
      "crop": [40, 60, 400, 180]
    }
  ],
  "fixes": []
}
```

The [complete working example](../examples/spec.json) includes detail pairs, color swatches, a simulation and the summary table.

## JSON fields

Use UTF-8 JSON with unique keys. Unknown fields are rejected. All text fields require nonempty plain text.

| Object | Required | Optional |
| --- | --- | --- |
| Report | `title`, `intro`, `fixes` array | `screens` array of sliders |
| Slider | `label`, `before`, `after`, `crop` | None by default |
| Fix | `number` (unique positive integer), `title`, `text`, `colors` array, `views` array | `optional` boolean |
| Color change | `where`, `before`, `after`, `measure`, `old`, `new` | `target` |
| Detail view | Same fields as a slider | `simulate` and `layout` |

Include at least one slider or fix. A fix needs at least one color change or detail view. Omit `screens` or use `[]` for a report without a slider.

- **Images** — For sliders and views, `before` and `after` are relative PNG paths. Use forward slashes, such as `dark/before.png`. Both sources must have identical dimensions. Absolute paths, traversal, links and special devices are rejected.
- **Crop** — Use four integers `[x, y, width, height]` in source pixels measured from the top left. The same crop applies to both images. Offsets must be nonnegative and dimensions positive. A full-frame rectangle counts as a whole image.
- **Simulation** — Choose `protan`, `deutan` or `tritan`. Omit for normal vision. Include a second view with the same crop to show both. The browser applies a reversible visual filter to the embedded crop.
- **Layout** — Omit for responsive placement, use `wide` for stacked panels or `small` for side-by-side details.
- **Scores** — Use text or finite numbers for `old`, `new` and `target`. Include units and describe the metric in `measure`. In a color change, `before` and `after` are text. Hex values with a leading # and three or six digits get swatches. The renderer displays your measurements verbatim. [Measure them first](measurements.md).

## Moving existing reports to this version

Install the optional dependency from [requirements.txt](../requirements.txt). Add an explicit crop to every slider and view. Existing specs with entire images fail closed by default. If you intentionally want complete screenshots, review all of them and append `--include-full-screens`. This allows **any** view in the report to omit its crop. Explicit smaller crops still apply.

The renderer decodes and re-encodes each distinct region as opaque RGB, flattening transparency onto white. PNG metadata and original compressed streams are omitted. Several overlapping crops can collectively reveal the whole screen. A slider can also show more than a detail. [Review the disclosure risks](../README.md#privacy).

## Limits and errors

Specs are limited to 1 MiB. Each PNG may be up to 32 MiB and 16,777,216 pixels. The renderer counts the entire source size once per distinct path and crop toward a 100 million pixel budget. Re-encoded PNGs may total up to 48 MiB before Base64 encoding. Split large reports or take smaller captures.

Exit 0 means the report was written. Input or output errors return 2. The destination must be a new `.html` file in an existing directory. If a write is interrupted, discard the partial output and choose another name.
