# Reading the scores

Color Check answers three separate questions. Can someone see the foreground against its surroundings? Can they tell the colors apart? Can they understand what the colors mean without recognizing a specific hue?

## Command line

Run from the skill directory using Python 3.11 or later.

```sh
python scripts/color_diff.py --bg "#fff" --text "label=#777"
python scripts/color_diff.py --bg "#fff" --large-text "heading=#777"
python scripts/color_diff.py "ready=#006600" "blocked=#ee0000" --json
```

The first command flags **4.48:1** for regular text. The second passes for large text. The third checks a pair without a background.

| Input | Behavior |
| --- | --- |
| `[name=]#hex` | Three or six hex digits. The # and name are optional. Quote shell arguments. |
| `--bg` | Compare each foreground with one opaque background. Required for text modes or a single color. |
| `--text` | Regular text, 4.5:1 minimum |
| `--large-text` | Large text, 3:1 minimum. Use only for at least 18 pt regular or 14 pt bold. |
| Neither text option | Meaningful graphics and active UI indicators, 3:1 minimum with an adjacent color |
| `--json` | Return `pairs` with names, distances and flagged vision modes, plus `contrast` with names, ratios and boolean flags |

Exit codes are **0** for no numeric flags, **1** for one or more flags and **2** for invalid arguments. Each pair is checked once. Group colors by what people need to distinguish together. Use separate runs for different surfaces, states, themes and text sizes.

## Contrast

Resolve CSS variables, opacity, overlays and blends first. Use the final opaque sRGB colors. For gradients or variable backgrounds, check the least favorable expected combination. Prefer specified text and background colors over antialiased edge pixels.

The script converts sRGB to linear RGB and applies WCAG relative luminance weights. Contrast runs from 1:1 to 21:1. Decisions use full precision, so a displayed 4.50:1 can still be flagged. Trust the flag near a threshold.

Review the scope of [WCAG 2.2 text contrast](https://www.w3.org/WAI/WCAG22/Understanding/contrast-minimum.html) and [non-text contrast](https://www.w3.org/WAI/WCAG22/Understanding/non-text-contrast.html). Decorative marks and inactive controls have exceptions. A visual improvement can still be useful even when it is advisory.

## Color differences

The script measures Euclidean distance in [Björn Ottosson's Oklab space](https://bottosson.github.io/posts/oklab/) and multiplies by 100. Identical colors score 0. Black and white score approximately 100. This is a distance, not a percentage.

For simulated vision it applies the severity 1.0 matrices from [Machado, Oliveira and Fernandes (2009)](https://doi.org/10.1109/TVCG.2009.113) to linear RGB, clips each channel to the display range and recomputes the distance. The HTML filters use the same matrices.

Distances below **15** for normal vision or **8** for any simulated mode trigger a review. These are project heuristics. Mark size, lighting, adjacent colors, motion, displays and individual vision all affect recognition. Test important workflows with people who use them.

## Meaning

The CLI cannot infer what a dot, line or border means. Check for a visible cue such as text, pattern, line style or shape independently of numerical flags. If a user must know whether a border is red or green to interpret an error, provide a second cue even if the colors are far apart.

Where the task only requires distinguishing lighter from darker, a contrast of at least 3:1 between the two colors can supply an additional distinction. Measure the two colors directly using `--bg`. See [WCAG 2.2 use of color](https://www.w3.org/WAI/WCAG22/Understanding/use-of-color.html).
