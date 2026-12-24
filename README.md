# Color Check

A [Claude Code skill](https://code.claude.com/docs/en/skills) for reviewing color accessibility in apps, games, charts and dashboards. It checks contrast, simulates three forms of color vision deficiency and looks for information conveyed by color alone. You get numbered recommendations and can preview them before approving changes.

**[Example review](examples/sample-report.md) · [Comparison guide](docs/comparisons.md) · [How scores work](docs/measurements.md) · [Privacy](#privacy)**

## See the difference

In this fictional release queue, both dots have good contrast against white. Under the protan simulation they look almost identical. Adding labels and a diamond for blocked releases lets a reader understand the queue even without color.

<img src="examples/comparison.png" width="620" alt="Release queue report showing the slider, two status comparisons and a score table. Under simulated protan vision, the original dots look similar. The proposed design labels Ready with a circle and Blocked with a diamond.">

[See the full interactive report layout](examples/comparison.png) or [build it locally](#try-the-interactive-example) to drag the divider yourself.

## Install in Claude Code

Use Python 3.11 or newer. The color checker uses the Python standard library. Only HTML reports and their tests require [Pillow](https://pypi.org/project/pillow/).

Clone into your personal skills folder to use Color Check across projects. If you already have a folder named `color-check`, review and back up your copy before updating.

**Windows PowerShell**

```powershell
git clone https://github.com/samseyller/color-check.git "$HOME/.claude/skills/color-check"
Set-Location "$HOME/.claude/skills/color-check"
```

**macOS or Linux**

```sh
git clone https://github.com/samseyller/color-check.git ~/.claude/skills/color-check
cd ~/.claude/skills/color-check
```

Alternatively, extract the repository into the same location. Check that `SKILL.md` sits directly inside `color-check/`. For a project-only installation, place the skill under that project's `.claude/skills/color-check/` and keep virtual environments out of version control.

## Use it

Open Claude Code in the project you want to review. Try one of these prompts.

```text
/color-check Review the checkout form in light and dark mode.
/color-check Compare the team markers in the multiplayer HUD.
/color-check Check the series and legend in src/charts/Revenue.tsx.
```

The skill asks Claude to report findings first. It checks actual backgrounds, distinguishes colors that appear together and keeps finding numbers stable. A follow-up such as **“Preview fixes 1 and 3”** requests a comparison in a temporary copy. **“Apply only fix 1”** authorizes just that change. Rendering a preview requires a working app and screenshot tools in your environment.

This is accessibility screening. Automated scores alone cannot establish WCAG conformance or predict every person's experience.

## Try the interactive example

From the skill folder, install the optional report dependency in an isolated environment. These commands generate an offline HTML file using the fictional screenshots in [examples](examples/). Open the printed path in a browser. Use a fresh filename each time.

**Windows PowerShell**

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe scripts/compare_page.py examples/spec.json --out "$env:TEMP/color-check-demo.html"
```

**macOS or Linux**

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python scripts/compare_page.py examples/spec.json --out "$(mktemp -d)/color-check-demo.html"
```

## Run a check without Claude

From the skill folder, run the following command. Substitute `python3` where needed.

```sh
python scripts/color_diff.py --bg "#ffffff" "ready=#006600" "blocked=#ee0000"
```

The protan distance is **1.1**, below the screening threshold of 8. The command exits with code 1 to signal a finding. Run the proposed fix with text contrast enabled.

```sh
python scripts/color_diff.py --text --bg "#ffffff" "ready=#0f766e" "blocked=#b45309" --json
```

The proposed pair scores **11.2** under the same simulation. The text contrast ratios are **5.47:1** and **5.02:1**. See the [measurement reference](docs/measurements.md) for options, interpretation and research sources.

## Privacy

The Python scripts run locally and make no network requests. Claude Code and your screenshot tools handle data under their own settings.

Before sharing a comparison report, check every crop and all of its text. Anyone with the file can recover every embedded image region, including hidden tabs, both sides of a slider and the original colors of a simulated view. Nothing is redacted automatically. Use fictional data where you can, and keep real reports and screenshots out of Git.

## Troubleshooting

- **Command missing in Claude Code** — Check the folder name and nesting, then start a fresh session and look in `/skills`. Local personal skills apply to local Claude Code sessions.
- **Pillow missing** — Use the same virtual environment's Python executable for installation and report generation. The color CLI works without Pillow.
- **Crop rejected** — Supply a smaller region in image pixels for every view and slider. Review the [comparison format](docs/comparisons.md) before opting into whole images.
- **Output already exists** — Choose another file name. The renderer protects existing files.

## Tests

After the [virtual environment setup](#try-the-interactive-example), run the tests with that environment's Python.

```sh
python -B -m unittest discover -s tests
```

## Project

Created by [@samseyller](https://github.com/samseyller/) · [MIT license](LICENSE)
