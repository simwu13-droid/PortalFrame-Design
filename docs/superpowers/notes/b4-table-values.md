# NZS 1170.2:2021 §B.4 — Attached Canopies Cp,n Table

**Source:** AS/NZS 1170.2:2021 "Structural Design Actions — Part 2: Wind Actions", Appendix B (normative)
**Clause:** Appendix B, §B.4 — "Attached canopies, awnings and carports (roofs)"
**Sub-clauses:** B.4.1 (net pressure shape factor), B.4.2 (frictional drag)
**PDF page reference:** Pages 95–96 of the PDF (printed as pp. 85–86 of the standard)

**Coverage:**
- Applies to canopies, awnings, or carports adjacent to enclosed buildings
- **Roof slope restriction: 10° or less** (i.e. pitch ≤ 10°)
- hc/h range: 0.1 to 1.0 (Table B.9); or hc/wc ≤ 0.5 and hc/h < 0.8 (Table B.10)
- Blockage assumption: goods stored under canopy ≤ 75% blockage (Note 1 of B.4.1)

---

## Equation

The aerodynamic shape factor is (Equation B.4):

```
Cshp = Cp,n * Ka * Kl
```

where:
- `Cp,n` = net pressure coefficient normal to the surface (Tables B.9 and B.10)
- `Ka` = area reduction factor (Clause 5.4.2)
- `Kl` = local pressure factor (Clause B.1.3)
- `Kp` does NOT appear (taken as 1.0)

Positive Cp,n = net downward pressure; negative = net upward pressure.

---

## Table B.9 — Net Cp,n for canopies and awnings attached to buildings — θ = 0° (wind normal to attached wall)

[Reference: Figure B.7(a) — open canopy or awning]

| Design case | hc/h | Cp,n |
|-------------|------|------|
| hc/h < 0.5 | 0.1 | +1.2, −0.2 |
| hc/h < 0.5 | 0.2 | +0.7, −0.2 |
| hc/h < 0.5 | 0.5 | +0.4, −0.2 |
| hc/h ≥ 0.5 | 0.5 | +0.5, −0.3 |
| hc/h ≥ 0.5 | 0.75 | +0.4, [−0.3 − 0.2(hc/wc)] or −1.5 (Note: whichever negative value has the lower magnitude) |
| hc/h ≥ 0.5 | 1.0 | +0.2, [−0.3 − 0.6(hc/wc)] or −1.5 (Note: whichever negative value has the lower magnitude) |

**Note from standard:** "Whichever negative value has the lower magnitude."

**Interpolation:** For intermediate values of hc/h, linear interpolation shall be used.

**Important:** Where both positive and negative Cp,n are listed (comma-separated), the canopy/awning shall be designed for BOTH downward (positive) and upward (negative) net pressures.

---

## Table B.10 — Net Cp,n for partially enclosed carports — θ = 0° and θ = 90°/270°

[References: Figure B.7(b) — wall on one side from building; Figure B.7(c) — wall on two sides]

**Applicable conditions:** hc/wc ≤ 0.5 AND hc/h < 0.8

| Configuration | Wind direction θ (degrees) | Cp,n |
|---------------|---------------------------|------|
| Wall on one side (attached to building) [Fig B.7(b)] | 0 | −0.7 |
| Wall on one side (attached to building) [Fig B.7(b)] | 90 | −1.0 |
| Wall on two sides [Fig B.7(c)] | 0 | −0.6 |
| Wall on two sides [Fig B.7(c)] | 270 | −1.2 |

---

## Parallel wind treatment (θ = 90° or 270°)

Quoted directly from §B.4.1:

> "For wind directions parallel to the wall of the attached building (θ = 90° or 270°), the canopy or awning shall be considered aerodynamically as a **free roof** and the net pressure coefficients (Cp,n) shall be obtained in accordance with Table B.4(A) or Table B.4(B) or, where the canopy is partially enclosed, from Table B.10."

So for open canopies/awnings with parallel wind:
- Use **Table B.4(A)** (monoslope free roofs, 0.25 ≤ h/d ≤ 1) with pitch α at the canopy slope
- Use **Table B.4(B)** (monoslope free roofs, 0.05 ≤ h/d < 0.25) if the geometry falls in that range
- For θ = 90°, Table B.4(A) with α = 0° applies (since h/d effectively makes pitch zero per §B.3.1 footnote)

For partially enclosed carports, use Table B.10 directly (θ = 90° → −1.0 for one-side wall; θ = 270° → −1.2 for two-side walls).

---

## Variable definitions (from standard and Figure B.7)

- **hc** = average height of canopy above ground
- **h** = height of the building (used for wind speed reference at average roof height h)
- **wc** = width of the canopy (half-width shown as wc/2 in Figure B.7(a))
- **θ = 0°** = wind direction normal to the attached wall (perpendicular to building face)
- **θ = 90° or 270°** = wind directions parallel to the attached wall

Wind speed for pressure calculations: Vdes,θ at average roof height h (the building height, NOT hc).

---

## Frictional drag (§B.4.2)

For wind parallel to the attached wall, frictional drag Cshp = Cf (Table B.3):
- Surfaces with ribs across wind: Cf = 0.04
- Surfaces with corrugations across wind: Cf = 0.02
- Smooth or ribs/corrugations parallel to wind: Cf = 0.01

Frictional drag on BOTH upper and lower surfaces plus drag on exposed members per Appendix C.

---

## Ambiguities / notes for implementation

1. **Two separate tables for hc/h < 0.5 vs ≥ 0.5:** In Table B.9, the boundary hc/h = 0.5 appears in both blocks with different Cp,n values (+0.4/−0.2 vs +0.5/−0.3). The design case column header distinguishes these — the lower block applies when hc/h ≥ 0.5.

2. **"Lower magnitude" note:** For hc/h ≥ 0.5 at rows 0.75 and 1.0, the negative Cp,n is expressed as a formula `[−0.3 − X(hc/wc)] or −1.5, whichever has lower magnitude`. "Lower magnitude" = less negative (i.e. min of the absolute values, so take the value closer to zero). This means if the formula gives a value more negative than −1.5, use −1.5 (since −1.5 has lower magnitude than e.g. −2.0).

3. **Pitch restriction:** The section explicitly states "roof slope of 10° or less." For pitches > 10°, the free-roof tables (B.4–B.7) should be used instead.

4. **Net Cp,n only — not split upper/lower:** The standard gives only the net pressure coefficient Cp,n (combined upper and lower surface). No separate internal/external Cp,e values are provided for this clause — these are already "net" coefficients, unlike the main building Clause 5.

5. **Ka and Kl apply:** Unlike the basic building envelope clause, Ka (area reduction) and Kl (local pressure, up to 3.0 for corners) do apply to canopies.

6. **Blockage limit:** Table B.9 values are only valid if blockage under canopy ≤ 75%. If goods store > 75%, a different analysis is needed (standard does not provide explicit Cp,n for that case in this clause).

7. **hc/wc dependency at high hc/h:** For tall canopies (hc/h = 0.75 or 1.0), the negative (uplift) coefficient depends on the aspect ratio hc/wc. This requires wc as an input parameter.

8. **Reference height for wind speed:** The standard says "use wind speed at average roof height (h)" — this is the parent building eave height h, NOT the canopy height hc.
