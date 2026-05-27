# Qt UI Redesign — Design Spec (SUPERSEDED)

**Status:** Superseded by [docs/superpowers/plans/2026-05-27-qt-ui-redesign.md](../plans/2026-05-27-qt-ui-redesign.md).

This v1 spec (2026-05-25) was an early brainstorm against the first prototype
revision. The user then refined the prototype using Claude Design, producing
the v1 prototype at:

- `Examples/portal-frame-design Claude design UI/project/Portal Frame Prototype v1.html`
- Plus `pf-controls.jsx` (primitives layer), `pf-app.jsx`, `pf-tabs.jsx`, `pf-frame.jsx`
- Brand reference: `Examples/portal-frame-design Claude design UI/project/brand/colors_and_type.css`

The refined v1 prototype establishes:
- Formsteel brand palette (Steel-01..04 + White + Energy)
- Brand fonts (Neue Haas Grotesk Display Pro + PP Supply Sans) — bundled
- "Section" pattern (eyebrow + hairline rule + body), not "Card"
- Hard-edged 2 px radii on interactive elements
- Energy is **rationed** — primary CTA + PASS state + focus halo only
- Active states use white/neutral, not energy

This invalidated the visual-language portion of this spec wholesale. The new
plan at `2026-05-27-qt-ui-redesign.md` rebuilds against the v1 prototype and
embeds the necessary token / primitive specs directly (no separate design
system document — per user direction).

## Decisions from this v1 spec that survive into the new plan

- The "Results" top-level tab is dropped; the right rail is the results surface.
- The Tweaks panel (live theme switcher) is a designer tool, not a product feature.
- No multi-window / dock floating panels — single-window engineering tool.
- 3D / cad3d integration is a separate roadmap, not part of the UI redesign.
- Tk `gui/` stays frozen until 2026-08-25; nothing in the redesign touches it.
- `compute_member_aggregations()` helper (4 logical roles, expandable to
  sub-members) is the right shape for the design-check rail.
- Member badges on canvas + hover banner + click-to-rail-highlight is the
  right interaction.
- Gable↔mono morph animation (canvas-only, backend unaffected) is the right
  treatment.

The prototype HTML this spec referenced (`Portal Frame Prototype.html`) remains
in the repo as a historical artifact alongside the v1 file.
