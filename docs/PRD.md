# Product Requirements Document — Portal Frame Generator

**Status:** Engineering reference · Toolkit-agnostic
**Last updated:** 2026-05-22
**Owner:** Formsteel Engineering
**Source of truth:** Derived from the mature Tkinter implementation (`portal_frame/gui/`) and the design specs under `docs/superpowers/specs/`. This document describes *the product*, independent of UI toolkit; it is the reference the in-progress Qt port (`portal_frame/gui_qt/`) must match.

---

## 1. Overview

### 1.1 Purpose
The Portal Frame Generator is a desktop application for the rapid structural design of **2D cold-formed steel (CFS) portal frames** to New Zealand standards. It lets a structural engineer define a frame's geometry, sections, and loads; runs an in-app finite-element analysis; checks member capacity and serviceability against AS/NZS codes; and exports a fully configured model to SpaceGass v14 for independent verification.

### 1.2 Problem statement
Producing a SpaceGass model for a portal frame by hand is slow and error-prone: load cases per AS/NZS 1170 must be enumerated manually, wind pressures derived from NZS 1170.2 tables, and CFS sections cross-referenced against Formsteel span tables. This tool automates that pipeline so an engineer goes from frame parameters to a verified, code-compliant model and a SpaceGass export in minutes.

### 1.3 Users
- **Primary:** Formsteel structural engineers designing CFS portal-frame buildings in New Zealand.
- **Assumed expertise:** Competent in AS/NZS 1170 loading and AS/NZS 4600 CFS design; familiar with SpaceGass.
- **Environment:** Windows desktop, often with SpaceGass installed locally.

### 1.4 Product context
- The application is the front end of a Formsteel design workflow. SpaceGass remains the system of record for the final analysis; this tool generates and pre-checks the model.
- It ships as a single Windows executable (PyInstaller) plus a CLI for scripted/batch generation.

### 1.5 Implementation status
The product is delivered through a desktop UI that is **mid-migration from Tkinter to a Qt UI** (PySide6 + PyVista/VTK). The Tkinter UI is the mature reference; the Qt UI is the active development target — chosen for its 3D-capable viewport, a prerequisite for planned 3D-modelling (`cad3d`) integration. Both UIs run against the same domain core, and the UI toolkit never affects computed results or exported output (NFR-UI-1). This document is the parity reference for the Qt UI; see [ARCHITECTURE.md](ARCHITECTURE.md) §13 for migration status.

**Qt tab structure (2026-05-22):**
`Frame` · `Gravity` · `Wind` · `Earthquake` · `Crane` · `Deflection` · `Combos`

The **Gravity tab** holds dead/live load inputs (FR-LOAD-1). The **Deflection tab** holds SLS limit ratios for apex deflection, eave drift, and canopy tip (FR-SLS-2); the canopy tip section is hidden until a canopy is enabled. All annotation labels (force-diagram values, load arrow values, dimensions) are draggable. **M8 — the Member Optimiser dialog port — is now complete.** The Qt UI has reached full feature parity with the Tk reference implementation.

---

## 2. Scope

### 2.1 In scope
- 2D single-span portal frames: gable (dual-pitch) and monopitch roofs.
- Cantilever canopy arms (left/right).
- Gantry crane loading on bracket nodes.
- Gravity, wind (NZS 1170.2:2021), and earthquake (NZS 1170.5:2004) loading.
- AS/NZS 1170.0 ULS/SLS load combinations.
- In-app FEM analysis (M / V / N / deflection) and ULS/SLS envelopes.
- AS/NZS 4600 member capacity checks and SLS deflection checks.
- Lightest-section / stiffener-layout optimisation.
- SpaceGass v14 text export and reactions CSV export.
- Interactive visualisation of geometry, loads, and result diagrams.

### 2.2 Out of scope
- 3D frames, multi-span / multi-bay frames (the data model is 3D-upgradeable but not exercised — see §9).
- Connection design, footing/foundation design.
- Hot-rolled steel, concrete, or timber design.
- Non-NZ loading standards.
- Acting as the final analysis authority — SpaceGass remains the verification engine.

---

## 3. Glossary

| Term | Meaning |
|---|---|
| **CFS** | Cold-formed steel. |
| **Topology** | The node/member graph of the frame — the universal intermediate representation (`FrameTopology`). |
| **Case** | An unfactored load case (e.g. G, Q, W1–W8, E+, E−, Gc, Qc, Hc). |
| **Combo** | A factored load combination (e.g. ULS-1 = 1.35G). |
| **ULS / SLS** | Ultimate / Serviceability Limit State. |
| **Cfig** | Aerodynamic shape factor for wind pressure (NZS 1170.2). |
| **Span table** | Formsteel CFS capacity tables (`docs/CFS_Span_Table.xlsx`). |
| **Station** | A sample point along a member where forces/deflections are reported. |
| **Envelope** | Per-station max/min across a set of combos, with the controlling combo recorded. |

---

## 4. Functional Requirements

Requirements are grouped by area and individually numbered. Each is **MUST** unless marked **SHOULD** (recommended) or **MAY** (optional). "AC" = acceptance criteria/notes.

### 4.1 Geometry (FR-GEO)

| ID | Requirement |
|---|---|
| **FR-GEO-1** | The user MUST be able to define a frame by: clear span, eave height, bay spacing, and roof type (gable or monopitch). |
| **FR-GEO-2** | Gable roofs MUST accept independent left and right pitches (α1, α2). The apex X position is **derived**: `apex_x = span · tan(α2) / (tan(α1) + tan(α2))`. Symmetric pitch is the default. |
| **FR-GEO-3** | Monopitch roofs MUST be defined by a single pitch; the ridge sits at the right eave. |
| **FR-GEO-4** | The system MUST generate a node/member topology: gable = 5 nodes / 4 members; mono = 4 nodes / 3 members (before crane/canopy/stiffener insertion). |
| **FR-GEO-5** | The system SHOULD warn when roof pitch < 3° (ponding risk) or > 30° (unusually steep). AC: warning is non-blocking. |
| **FR-GEO-6** | The user MUST be able to attach a cantilever **canopy** arm to the left and/or right side, defined by attach height, horizontal projection, pitch, and CFS section. Tip height = `attach_height − projection · tan(pitch)`. |
| **FR-GEO-7** | A canopy attaching below eave height MUST split the column member at the attach height; a canopy at exactly eave height MUST reuse the existing eave node. |
| **FR-GEO-8** | Canopy attach height MUST be validated as `0 < attach_height ≤ eave_height`; the UI MUST surface an error when violated. |
| **FR-GEO-9** | The user MUST be able to enable a **gantry crane**, which inserts bracket nodes into both columns at the rail height, splitting each column into two sub-members. AC: ignored if rail height ≤ 0 or ≥ eave height. |

### 4.2 Sections & Section Library (FR-SEC)

| ID | Requirement |
|---|---|
| **FR-SEC-1** | The system MUST read CFS section definitions from SpaceGass XML library files (`.slsc`), primarily the Formsteel "FS" library. |
| **FR-SEC-2** | The library name MUST be normalised from the filename at parse time (e.g. `LIBRARY_SG14_SECTION_FS.slsc` → `"FS"`) and stored on each section. |
| **FR-SEC-3** | Section properties stored in mm in the XML MUST be exposed/converted consistently (mm for display, m for SpaceGass output). |
| **FR-SEC-4** | The user MUST be able to assign a column section and a rafter section independently. |
| **FR-SEC-5** | The user MUST be able to make a member **vary along its length** ("stiffener segments"): an ordered list of (length, section) segments per column and per rafter, with optional left/right mirroring. |
| **FR-SEC-6** | Section pickers SHOULD be searchable/filterable. |
| **FR-SEC-7** | The build MUST locate the section library at the SpaceGass install path, falling back to a bundled copy. |

### 4.3 Loads (FR-LOAD)

#### Gravity
| ID | Requirement |
|---|---|
| **FR-LOAD-1** | The user MUST be able to enter superimposed dead load on roof (kPa), wall cladding dead load (kPa), and imposed roof live load (kPa, default 0.25 per AS/NZS 1170.1). |
| **FR-LOAD-2** | The user MUST be able to include or exclude member self-weight in the dead-load case. |
| **FR-LOAD-3** | Area loads (kPa) MUST be converted to member line loads using the bay spacing as tributary width. |

#### Wind — NZS 1170.2:2021
| ID | Requirement |
|---|---|
| **FR-LOAD-10** | The system MUST generate **8 standard wind cases**: W1–W4 crosswind (θ = 0°/180° × uplift/downward), W5–W8 transverse (θ = 90°/270° × uplift/downward). |
| **FR-LOAD-11** | Wind pressure MUST be computed as `Wu = Cfig · qu`, with `Cfig = Cp,e·Kc,e − Cp,i·Kc,i` (Eq 5.2(1)/5.2(2)). |
| **FR-LOAD-12** | Crosswind cases (W1–W4) MUST split the roof at the ridge into left/right rafter zones with remapped 0–100% percentages, because Table 5.3(A) zones vary across the span. |
| **FR-LOAD-13** | Transverse cases (W5–W8) MUST treat roof pressure as **uniform** across the 2D frame; zones vary along the building length, not the span. Table 5.3(A) is used with `h/d` where **d = building length**, clipped to the zones that fit within the building length, worst case taken. |
| **FR-LOAD-14** | Leeward external pressure coefficient MUST be looked up from Table 5.2(B) by d/b ratio and roof pitch — never hardcoded. |
| **FR-LOAD-15** | Internal pressure coefficient Cp,i MUST differ by envelope: +0.2 (max uplift), −0.3 (max downward), per Table 5.1(A). |
| **FR-LOAD-16** | Wall wind loads MUST be applied as global-X forces; rafter wind loads as local-Y (normal to surface). |
| **FR-LOAD-17** | The user MUST be able to review and override generated wind pressures per surface before analysis. |
| **FR-LOAD-18** | Canopy wind coefficients Cp,n MUST be auto-generated from NZS 1170.2 §B.4 Table B.9 (attached-canopy), keyed by hc/h and hc/wc ratios, and MUST be user-overridable. |

#### Earthquake — NZS 1170.5:2004
| ID | Requirement |
|---|---|
| **FR-LOAD-20** | The system MUST compute equivalent-static seismic forces: `V = Cd(T1) · Wt`, `Cd(T1) = Ch(T1)·Z·R·N(T,D)·Sp / kμ`. |
| **FR-LOAD-21** | The fundamental period MUST default to `T1 = 1.25 · 0.085 · hn^0.75` (steel MRF, Cl 4.1.2.1), with a user override. |
| **FR-LOAD-22** | `kμ` MUST follow Cl 5.2.1.1: `kμ = μ` if T1 ≥ 0.7 s, else `kμ = (μ−1)·T1/0.7 + 1`. |
| **FR-LOAD-23** | The design action coefficient MUST be floored: `Cd(T1) ≥ max(0.03, Z·R·0.02)`. |
| **FR-LOAD-24** | The hazard factor Z MUST auto-fill from a 129-location table (Table 3.3, Amdt 1). The spectral shape factor Ch(T1) MUST use the non-bracketed Table 3.1 values (equivalent-static method) for soil classes B–E. |
| **FR-LOAD-25** | Seismic weight Wt MUST use the top-half tributary mass: full roof SDL + half wall SDL + half column self-weight + full rafter self-weight + user extra mass. |
| **FR-LOAD-26** | Base shear MUST be split equally to the two eave nodes (`F_node = V/2`); crane seismic force MUST be applied at bracket nodes as `F = Cd·(Gc + 0.6·Qc)/2`. |
| **FR-LOAD-27** | SLS earthquake MUST use `Sp_sls = 0.7` (Cl 4.4.4) and `kμ_sls = 1.0`. |
| **FR-LOAD-28** | The system SHOULD display the near-fault distance D for the selected location as a hint; N(T,D) is entered by the engineer, not auto-derived. |

#### Crane
| ID | Requirement |
|---|---|
| **FR-LOAD-30** | The user MUST be able to enter crane dead (Gc) and live (Qc) vertical loads per bracket (left/right). |
| **FR-LOAD-31** | The user MUST be able to add any number of pre-factored transverse (horizontal) crane combos (Hc), each with left/right bracket values, for both ULS and SLS. |
| **FR-LOAD-32** | Combinations MUST be generated both with and without the crane present (a crane is not always positioned at the analysed frame). |

### 4.4 Load Combinations (FR-COMBO) — AS/NZS 1170.0:2002

| ID | Requirement |
|---|---|
| **FR-COMBO-1** | ULS combinations MUST include: `1.35G`; `1.2G + 1.5Q`; `1.2G + Wu` and `0.9G + Wu` per wind case; `1.0G + E+` and `1.0G + E−` when earthquake is enabled. |
| **FR-COMBO-2** | SLS combinations MUST include: `G + 0.7Q`; `G`; `G + Ws` per wind case; `G + E(s)` when earthquake is enabled; and `Ws`-only ("wind only") cases. |
| **FR-COMBO-3** | Companion live load MUST drop out of wind combinations (ψc = 0.0 for roofs, Table 4.1). |
| **FR-COMBO-4** | Combos MUST be named sequentially (`ULS-1, ULS-2, …`, `SLS-1, SLS-2, …`) and, in SpaceGass output, numbered from case 101 (ULS) and 201 (SLS). |
| **FR-COMBO-5** | Each combo MUST carry a human-readable description (e.g. `"1.2G + W1"`) usable in dropdowns and reports. |
| **FR-COMBO-6** | Combos MUST be grouped into load-case groups (ULS-GQ, ULS-Wind, ULS-EQ, SLS-Wind, SLS-EQ, SLS-Wind Only). |

### 4.5 Analysis (FR-ANALYSIS)

| ID | Requirement |
|---|---|
| **FR-ANALYSIS-1** | The system MUST run an in-app 2D finite-element analysis of every unfactored case, producing per-station axial (N), shear (V), moment (M), and local deflections. |
| **FR-ANALYSIS-2** | Factored combo results MUST be obtained by **linear superposition** of unfactored case results. |
| **FR-ANALYSIS-3** | The system MUST compute ULS, SLS, and SLS-Wind-Only **envelope curves** — per-station max/min with the controlling combo recorded. |
| **FR-ANALYSIS-4** | Sign conventions MUST be consistent and documented: axial +ve = tension; moment +ve = sagging. |
| **FR-ANALYSIS-5** | Analysis MUST be solver-agnostic behind a common interface so the FEM engine can be replaced (see Architecture §4.4). |
| **FR-ANALYSIS-6** | Reactions MUST be computed per case and aggregated to envelope (max/min) reactions per support node. |

### 4.6 Base Supports (FR-SUP)

| ID | Requirement |
|---|---|
| **FR-SUP-1** | Each base MUST be configurable as **Pinned**, **Fixed**, or **Partial** (rotational spring). |
| **FR-SUP-2** | Partial fixity MUST model a rotational spring `kθ = α · 4EI/L` (α = user %, E = 200 GPa, I = column section Iz, L = eave height). |
| **FR-SUP-3** | A single shared fixity percentage MUST apply wherever either base is Partial. |
| **FR-SUP-4** | When `sls_partial_only` is set (default), the solver MUST run each case twice — pinned bases (ULS) and partial springs (SLS) — because rotational springs change stiffness and results cannot be superposed across stiffness states. When unset, partial fixity applies to both ULS and SLS in a single pass. |
| **FR-SUP-5** | SpaceGass export MUST remain pinned regardless of partial fixity; a header comment MUST note the modelled fixity and whether it applies to SLS only or ULS+SLS. |

### 4.7 Member Design Checks (FR-DESIGN) — AS/NZS 4600

| ID | Requirement |
|---|---|
| **FR-DESIGN-1** | The system MUST check every member's ULS capacity using Formsteel span-table lookups: φNc (compression), φMbx (bending), φVy (shear), interpolated linearly between integer-metre columns (clamped 1–25 m). |
| **FR-DESIGN-2** | Three independent interaction checks MUST be evaluated per member, each across every ULS combo with co-existing N\*/M\*/V\* from the **same** combo: Cl 3.5.1 `N*/φN + M*/φMbx`; Cl 3.3.5 `(M*/φMs)² + (V*/φVy)²`; shear-alone `V*/φVy`. |
| **FR-DESIGN-3** | Tension capacity MUST be computed as `φNt = 0.85 · kt · An · fu` (kt = 1, An = Ag, fu = 550 MPa for G550). |
| **FR-DESIGN-4** | A member MUST be reported PASS only if all three checks ≤ 1.0; FAIL otherwise; **NO_DATA** when the section has no span-table entry. |
| **FR-DESIGN-5** | Effective lengths for column and rafter MUST be user inputs. |
| **FR-DESIGN-6** | Each design check MUST record the controlling combo for each of the N+M, M+V, and shear checks. |

### 4.8 Serviceability Checks (FR-SLS)

| ID | Requirement |
|---|---|
| **FR-SLS-1** | The system MUST check **apex vertical deflection** (worst |dy| at the ridge, reference = span) and **eave horizontal drift** (worst |dx| at an eave node, reference = eave height). |
| **FR-SLS-2** | Each metric MUST be checked separately for **wind** and **earthquake** categories, each with a user-set limit (defaults: apex L/180 wind, L/360 EQ; drift h/150 wind, h/300 EQ). |
| **FR-SLS-3** | SLS combos MUST be classified by description: containing `E+`/`E−` → earthquake; everything else → wind. |
| **FR-SLS-4** | Results MUST report the **actual** deformation ratio reached (e.g. L/293), not just the design limit, with the controlling combo. |

### 4.9 Optimisation (FR-OPT)

| ID | Requirement |
|---|---|
| **FR-OPT-1** | The user MUST be able to search for the **lightest passing layout** for the column and/or rafter (per-member opt-in). |
| **FR-OPT-2** | The optimiser MUST return the provable global mass minimum (in `optimal` mode) using a hybrid coordinate-descent + pruned-coupled-verifier search. |
| **FR-OPT-3** | The optimiser MUST score layouts on ULS capacity, SLS apex deflection, and SLS eave drift. |
| **FR-OPT-4** | The optimiser MUST offer speed/accuracy modes: `optimal` (provably optimal), `fast` (≥99%), `quickest` (~90–95%). |
| **FR-OPT-5** | When "member varies along beam" is OFF, the optimiser MUST consider only uniform single-section layouts. |
| **FR-OPT-6** | The optimiser SHOULD support multi-core evaluation and MUST allow cancellation (best-effort). |
| **FR-OPT-7** | Optimiser results MUST be applied only on explicit user acceptance (Accept/Cancel), never silently. |

### 4.10 Export (FR-EXPORT)

| ID | Requirement |
|---|---|
| **FR-EXPORT-1** | The system MUST export a SpaceGass v14 text file (`Version 1420` header). |
| **FR-EXPORT-2** | SECTIONS MUST reference the library by name (e.g. `1,"63020S2","FS"`) — never inline property definitions — so SpaceGass renders 3D sections. |
| **FR-EXPORT-3** | MEMBFORCES, NODELOADS, UNITS, and LOAD CASE GROUPS blocks MUST conform exactly to the SpaceGass v14.25 text format (column order, unit strings, keywords). See Architecture §8 for format invariants. |
| **FR-EXPORT-4** | The system MUST export a reactions CSV — one row per (case, node). |
| **FR-EXPORT-5** | Output MUST be byte-identical between the package entry points and the backward-compatible root wrappers. |

### 4.11 Visualisation (FR-VIZ)

| ID | Requirement |
|---|---|
| **FR-VIZ-1** | The system MUST render the frame geometry to scale with nodes, members, supports, and dimension annotations (span, eave, ridge, pitches, canopy). |
| **FR-VIZ-2** | The user MUST be able to view, per selected case/combo, the load arrows, and the M / V / N / deflection diagrams. |
| **FR-VIZ-3** | Diagram types MUST be independently toggleable (multiple visible at once) and independently scalable. |
| **FR-VIZ-4** | The user MUST be able to pan, zoom, and fit-to-window; and scale a diagram via a held-key + scroll-wheel shortcut. |
| **FR-VIZ-5** | The system MUST provide ULS and SLS overlays colour-coding members by utilisation (green ≤ 0.85, amber ≤ 1.0, red > 1.0, grey = no data). |
| **FR-VIZ-6** | Annotation labels (dimensions, peak values, utilisation, deflection ratios) MUST be draggable, with positions persisting across redraws. |
| **FR-VIZ-7** | The case dropdown MUST always list every load case so the user can inspect applied loads without running analysis. |
| **FR-VIZ-8** | The system SHOULD provide a per-member detail view (M/V/N/δ chart + points-of-interest) on demand. |

### 4.12 Persistence (FR-PERSIST)

| ID | Requirement |
|---|---|
| **FR-PERSIST-1** | The user MUST be able to save and load the full frame configuration as a JSON file. |
| **FR-PERSIST-2** | The system MUST maintain a recent-files list and auto-restore the last session on startup. |
| **FR-PERSIST-3** | A JSON config MUST be loadable from the CLI for headless/batch generation. |
| **FR-PERSIST-4** | The system MUST be able to emit an example/template JSON config. |

### 4.13 CLI (FR-CLI)

| ID | Requirement |
|---|---|
| **FR-CLI-1** | The CLI MUST list available CFS sections. |
| **FR-CLI-2** | The CLI MUST generate a SpaceGass file from a JSON config, from built-in defaults, or write an example config. |

---

## 5. Non-Functional Requirements (NFR)

| ID | Requirement |
|---|---|
| **NFR-PERF-1** | Geometry/diagram redraws on parameter change MUST feel interactive (debounced, sub-second for a single frame). |
| **NFR-PERF-2** | Diagram scale changes via scroll MUST update the curve live without perceptible input lag. |
| **NFR-PERF-3** | Application startup SHOULD be minimised; heavy/optional dependencies (FEM engine, spreadsheet reader) SHOULD be deferred off the startup path. |
| **NFR-PLAT-1** | The product MUST run on Windows 10/11 as a single packaged executable, with no Python install required by the end user. |
| **NFR-PLAT-2** | Console output MUST avoid characters outside cp1252 (e.g. `mm2`, not `mm²`). |
| **NFR-LIC-1** | All third-party dependencies MUST be free for commercial use (MIT/BSD/Apache/LGPL-dynamic). No GPL, no paid licences, no legal-dispute risk. |
| **NFR-ACC-1** | Standards calculations MUST be implemented as pure, unit-tested functions traceable to the cited AS/NZS clauses. |
| **NFR-QUAL-1** | Source files SHOULD target ≤ 500–800 lines, split by single responsibility. |
| **NFR-TEST-1** | Standards, models, I/O, solver, and check logic MUST be covered by an automated unit-test suite that passes before release. |
| **NFR-UI-1** | The product MUST be deliverable through more than one UI toolkit against the same domain core; UI choice MUST NOT alter computed results or exported output. |

---

## 6. Standards Traceability

| Standard | Used for | Requirements |
|---|---|---|
| AS/NZS 1170.0:2002 (Amdt 1–5) | ULS/SLS load combinations, Table 4.1 factors | FR-COMBO-1…6 |
| AS/NZS 1170.1 | Imposed roof live load | FR-LOAD-1 |
| AS/NZS 1170.2:2021 | Wind pressures, 8-case generation, canopy §B.4 | FR-LOAD-10…18 |
| NZS 1170.5:2004 (Amdt 1) | Equivalent-static earthquake | FR-LOAD-20…28 |
| AS/NZS 4600 | CFS member capacity (Cl 3.3.5, 3.5.1) | FR-DESIGN-1…6 |
| SpaceGass v14.25 text format | Model export | FR-EXPORT-1…5 |

---

## 7. Key User Flows

1. **New design → export:** define geometry → assign sections → enter loads → generate wind cases → review/override pressures → analyse → inspect diagrams & checks → export SpaceGass file.
2. **Optimise:** define geometry/loads → open optimiser → opt in column/rafter → run → review preview → Accept or Cancel.
3. **Batch:** author JSON config → run CLI with `--config` → SpaceGass file produced headlessly.
4. **Resume:** launch → last session auto-restored → continue editing.

---

## 8. Assumptions & Constraints

- The engineer is responsible for the final SpaceGass verification; this tool pre-checks but does not certify.
- Section capacity depends on Formsteel span tables; sections absent from the tables yield NO_DATA, not a failure.
- Moment amplification factor αn (AS/NZS 4600 Cl 3.5.1) is intentionally omitted — the linear interaction is conservative and adequate for typical NZ portal frames.
- The frame is single-span, single-storey, planar.

---

## 9. Future / Out-of-Scope Extensions

The data model and solver interface are deliberately 3D-upgradeable. Candidate future work:
- 3D frame builder producing a `FrameTopology` consumed unchanged by writers/solvers.
- Additional output writers (DXF, IFC).
- Additional solvers (OpenSees) behind the existing solver interface.
- Longitudinal/diagonal wind cases (the `WindCase` model already carries direction/envelope metadata).
- Connection and footing design modules.

---

## 10. Acceptance / Definition of Done

A release is acceptable when:
1. All **MUST** functional requirements are implemented and exercised.
2. The automated test suite passes (NFR-TEST-1).
3. SpaceGass exports open without error in SpaceGass v14.25 (FR-EXPORT-3).
4. Output is byte-identical across entry points (FR-EXPORT-5).
5. All dependencies satisfy NFR-LIC-1.