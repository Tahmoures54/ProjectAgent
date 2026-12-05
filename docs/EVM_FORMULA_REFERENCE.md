# ProjectAgent — EVM formula and data-quality reference

This document records the calculation contract exercised by `pms_app/utils/evm.py` and the actual-cost ledger. It is an implementation reference, not a claim of full AACE/PMI certification or Primavera parity.

## Core values

- **BAC** — budget at completion from the effective approved baseline snapshot when one exists. If no approved-baseline history exists, legacy operational fields remain the fallback.
- **PV** — planned value from the approved snapshot's baseline dates or an explicit planned-progress percentage. Missing planned value remains unavailable; partial portfolio PV is not presented as a complete total.
- **EV** — BAC multiplied by actual progress percentage, clamped to 0–100%.
- **AC** — cumulative posted actual-cost ledger entries in the project's base currency through the report cut-off. Draft entries are excluded. A correction is a new dated reversal entry; posted entries are immutable.

## Formula set

| Metric | Formula | Availability rule |
|---|---|---|
| CV | EV − AC | AC must be known |
| SV | EV − PV | PV must be known |
| CPI | EV ÷ AC | AC must be positive |
| SPI | EV ÷ PV | PV must be positive |
| EAC | BAC ÷ CPI | CPI must be positive |
| EAC fallback | AC + (BAC − EV) | Used only when AC and progress are positive but CPI is unavailable |
| ETC | EAC − AC | EAC and AC must be known |
| VAC | BAC − EAC | EAC must be known |
| TCPI | (BAC − EV) ÷ (BAC − AC) | Remaining funds (BAC − AC) must be positive |

The independent aggregate fixture in `tests/test_evm_integrity.py` verifies BAC=4,000, EV=1,000, AC=1,600, PV=1,400, CPI=0.6250, SPI=0.7143, EAC=6,400, ETC=4,800, VAC=−2,400 and TCPI=1.2500.

## Missing and invalid data

- Missing AC is not zero. If any included item lacks ledger AC, aggregate AC-dependent metrics (CV, CPI, EAC, ETC, VAC and TCPI) remain unavailable.
- Missing PV is not zero. If any included item lacks PV, aggregate SV and SPI remain unavailable.
- Zero denominators do not produce infinity, NaN or fabricated zero indices.
- TCPI is unavailable when BAC − AC is zero or negative.
- Mixed currencies are rejected. Dated FX conversion is not implemented; do not aggregate currencies by simply summing nominal amounts.
- Monetary outputs are rounded to two decimal places; performance ratios are rounded to four decimal places.

## Historical cut-off and baseline rules

- Ledger AC is filtered by both `cost_date <= report_date` and `posted_at < start_of_day(report_date + 1)`. A back-dated cost posted after the historical cut-off does not rewrite what was knowable at that date.
- The effective approved baseline is resolved for the report date. If approved-baseline history exists but no baseline was effective on that date, the result is unavailable rather than falling back to mutable current fields.
- Approved baseline snapshots and their item/dependency rows are immutable. Re-baselining creates a new version.
- A one-day baseline is a step: PV is zero before the scheduled day and reaches full BAC on that day.

## Acceptance boundary

The tests cover formula arithmetic, missing AC/PV, zero and negative remaining funds, mixed-currency rejection, historical ledger cut-offs, approved-baseline selection, and one-day baselines. This does not replace:
- independent review of project-specific accounting policies and EAC method selection;
- dated FX-rate integration;
- working-day calendars for schedule calculations;
- customer UAT and formal project-controls sign-off.
