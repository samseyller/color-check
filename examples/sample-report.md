# Example review · Release queue

**Scope** — Fictional staging dashboard, light theme. The status column needs a second cue. Both dots have good contrast against white.

| # | Where | Current colors | Measurements | Color only? | Recommended fix |
| --- | --- | --- | --- | --- | --- |
| 1 | [Release queue](before.png), status column | Ready `#006600`, Blocked `#ee0000` | 7.24:1 and 4.53:1 on white. Protan distance 1.1, target 8. | Yes | Label both statuses. Use a teal circle for Ready and an amber diamond for Blocked. |

## Preview of fix 1

| Before | Proposed |
| --- | --- |
| ![Three services with green, red and green dots](before.png) | ![Circles labelled Ready and a diamond labelled Blocked](after.png) |

The proposed colors are Ready `#0f766e` and Blocked `#b45309`. Text contrast on white reaches 5.47:1 and 5.02:1 respectively. Protan distance rises to 11.2. The labels also work in grayscale. Check that localized labels fit on narrow screens.

**Coverage** — Only the supplied light-theme screenshots were measured. Dark mode, keyboard focus, hover states and real user testing remain unchecked.

**Recommendation** — Apply fix 1 after reviewing the [comparison](comparison.png). The example leaves project files unchanged.

[Generate the interactive version](../README.md#try-the-interactive-example) · [Inspect the sample JSON](spec.json)
