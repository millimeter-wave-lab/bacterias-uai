# PROJECT CONTINUATION DOCUMENT
## 16 October 2026, 00:10

### 1. PROJECT IDENTITY

- **Project Name:** `bacterias-uai` / TID-Ian
- **What This Project Is:** A research repository for detecting and differentiating bacteria such as *Salmonella* and *E. coli* using FTIR spectroscopy. It contains raw/processed spectra, exploratory PCA/HCA analysis, and a low-resolution FTIR instrument simulation.
- **Primary Objective:** Compare biological clustering and exploratory classification after reducing FTIR spectra to simulated channels from a 10-filter wheel and a 51-position diffraction-grating design.
- **Strategic Intent:** Assess whether a lower-resolution, potentially cheaper instrument can preserve useful species/strain separation while making limitations from site, protocol, noise, and spectral coverage explicit.
- **Hard Constraints:** Preserve absorbance/transmittance semantics; do not extrapolate across missing spectral segments; use `origen` to distinguish UC and UAI; keep metadata/labels aligned with spectra; do not treat theoretical instrument curves as experimental calibration.
- **Project Memory Files:** none found. No `CLAUDE.md`, `AGENTS.md`, `.cursorrules`, `.cursor/rules`, or `copilot-instructions.md` was found.

### 2. WHAT EXISTS RIGHT NOW

- **Repo state:** Git repository on branch `TID-Ian`, tracking `origin/TID-Ian`. HEAD is `57b6009` (`feat: Implementación de parser para convertir archivos RAW deOPUS en formato XML a formato CSV.`). The working tree contains many added/generated files and modified notebooks/modules; there is no clean working tree. The exact status was captured on 16 Oct 2026.
- **Does it run right now?** The focused Python validation passes. It loads the segmented positive-only CSV, retains 194 common spectral columns, separates 10 UC and 10 UAI samples, and simulates 10 filter channels. No full repository test suite is present or known.
- **What is built and working:**
  - RAW/OPUS-to-CSV/XML-related analysis artifacts and exploratory notebooks.
  - `notebooks/analisis.ipynb` compares UC with UC+UAI, labels `origen`, identifies negative spectral columns, creates a positive-only labeled DataFrame, and runs PCA.
  - `notebooks/simulación_instrumento/simular_instrumentos_ftir.py` defines filter/grating designs, CSV parsing, segmented loading, optical response integration, simulation, PCA/clustering metrics, plotting, grouped CV, cross-site evaluation, and exports.
  - `Simulacion_FTIR_UC_UAI_Filtros_Red.ipynb` imports and reloads the shared module, loads `muestras_etiquetadas_UC_UAI_positivas.csv`, and runs the segmented simulation.
  - Generated simulation outputs exist under `notebooks/simulación_instrumento/resultados_ftirsimulacion/`, plus channel CSVs and a theoretical response PNG.
- **What is partially built:** The notebook still contains an older duplicate `load_sources` implementation in its first code cell. The active data path uses the imported/reloaded `load_segmented_sources`, so the duplicate is currently dead/stale but confusing.
- **What is broken or blocked:** The positive-only segmented data does not cover every filter/grating channel fully; the code emits coverage warnings and renormalizes truncated bands. The source spectra include negative absorbance values in some regions; simulation currently warns on them, while transmittance validation can reject values outside its allowed range depending on signal type. The project docs still describe the older full 800–1300 continuous-coverage workflow and should be reconciled before relying on them.
- **What has NOT been started yet:** No experimental calibration of real filter/slit response, source/detector response, noise, drift, center-wavelength error, or prototype measurements. No formal test suite or reproducible benchmark protocol has been added.

### 3. ARCHITECTURE & TECHNICAL MAP

- **Tech stack / tools / platforms:** Python in a local `.venv`; pandas, NumPy, SciPy, matplotlib, seaborn, scikit-learn, Jupyter notebooks, and VS Code/Jupyter execution. Windows paths are used in the workspace.
- **Key files, folders, data structures, or services:**
  - `datos/brutos/`: source CSV/XML spectra, metadata, dendrograms, and distance matrices.
  - `datos/muestras_etiquetadas_UC_UAI.csv`: combined UC/UAI table with `origen` and metadata.
  - `datos/muestras_etiquetadas_UC_UAI_positivas.csv`: combined table retaining only non-negative spectral columns while preserving labels; it is segmented rather than a continuous spectral grid.
  - `notebooks/analisis.ipynb`: exploratory preprocessing, PCA, HCA, origin labeling, negative-column inspection, and exports.
  - `notebooks/simulación_instrumento/simular_instrumentos_ftir.py`: reusable implementation for the simulation.
  - `notebooks/simulación_instrumento/Simulacion_FTIR_UC_UAI_Filtros_Red.ipynb`: user-facing simulation notebook; it reloads the module and aliases `load_sources` as `load_segmented_sources`.
  - `notebooks/simulación_instrumento/LEEME_simulacion_FTIR.md`: simulation documentation, partly stale because it still describes continuous coverage.
  - `notebooks/simulación_instrumento/resultados_ftirsimulacion/`: generated spectra, PCA scores, cluster metrics, and validation CSVs.
- **How the system works end-to-end:**
  1. Read a wide, long, or transposed spectra CSV and parse numeric wavenumber headers.
  2. Join metadata by `name`; use the combined table's `origen` as the internal `site` value and build `sample_id` as `UC::name` or `UAI::name`.
  3. For multiple source entries, retain only spectral columns common to all loaded tables. For the current combined CSV there is one source entry, so the 194 available positive spectral columns are retained.
  4. Preserve gaps in the segmented grid; do not interpolate across missing spectral regions.
  5. Build Gaussian optical responses in wavelength space and integrate transmitance with segment-aware quadrature weights.
  6. Convert integrated transmission back to effective absorbance for the filter-wheel and diffraction-grating designs.
  7. Run PCA, KMeans/ARI, silhouette metrics, grouped validation, cross-site validation, plots, and CSV exports.
- **Commands that matter:**
  - `& .\.venv\Scripts\python.exe -c "from notebooks.simulación_instrumento.simular_instrumentos_ftir import load_segmented_sources, filter_design, simulate; s={'UC_UAI': {'spectra':'datos/muestras_etiquetadas_UC_UAI_positivas.csv','metadata':'datos/muestras_etiquetadas_UC_UAI_positivas.csv'}}; X,M=load_segmented_sources(s); Y,_=simulate(X, filter_design()); assert X.shape == (20, 194); assert Y.shape == (20, 10); assert M.site.value_counts().to_dict() == {'UC': 10, 'UAI': 10}; print('OK')"`
  - Open `Simulacion_FTIR_UC_UAI_Filtros_Red.ipynb` in VS Code, run the import/reload cell before the data-loading cell, then run the notebook cells in order.
  - `git status --short --branch` and `git log -5 --oneline --decorate` to ground a future session.
- **Naming conventions or standards in use:** Spanish descriptive names in notebooks and simulation metadata; wavenumbers are `cm-1`/cm⁻¹ and wavelengths are µm; simulation outputs use names such as `ftir_original`, `rueda_filtros`, and `red_difraccion`; `origen` values are `UC` and `UAI`.
- **External dependencies:** No external API or service. Dependencies are local Python packages in `.venv`; no secrets or environment-backed service configuration is known.

### 4. RECENT WORK — WHAT JUST HAPPENED (HIGH PRIORITY)

- **What was worked on in this session:** The project was handed off after iterative fixes to combine UC/UAI spectra, preserve labels, support segmented spectra, and align filter constants with the supplied filter table. The final direct edit in this session updated `FILTERS` in `simular_instrumentos_ftir.py`.
- **What decisions were made and WHY:**
  - A single combined labeled table is the source of truth; `origen` is the institution label.
  - Segmented spectra are handled by retaining measured/common columns and using segment-aware integration. Interpolation across absent spectral blocks would fabricate data and distort optical simulation.
  - The notebook explicitly calls `importlib.reload(simular_instrumentos_ftir)` because a stale imported module previously caused the old continuous-range validation to keep running in the notebook kernel.
  - The primary filter constants were changed to match the supplied table exactly: centers 8.00, 8.50, 9.00, 9.50, 10.00, 10.50, 11.10, 11.60, 12.00, 12.40 µm; FWHM 500, 500, 500, 500, 300, 300, 500, 500, 500, 250 nm. `OPTIONAL_FILTERS` remains `(9.00, 500)` and `(10.76, 200)` because those are optional alternatives, not part of the ten-filter table.
- **What changed in the system:**
  - `simular_instrumentos_ftir.py` now has `load_segmented_sources`, keeps only common spectral columns, preserves `origen` as `site`, integrates segment-aware optical responses, and uses measured points for `raw_reference`.
  - The simulation notebook imports `load_segmented_sources`, reloads the module, and uses the positive-only combined CSV.
  - `FILTERS` was corrected from the older `9.08/180`, `10.00/370`, `10.56/370` values to `9.00/500`, `10.00/300`, `10.50/300`.
- **What was discussed but NOT yet implemented:** Cleaning the notebook's stale duplicate loader; updating `LEEME_simulacion_FTIR.md` to describe segmented support and the current combined CSV; adding focused automated tests; deciding whether negative absorbance values should be clipped, rejected, or treated as valid baseline-corrected absorbance; calibrating real instrument response.
- **Open threads or unresolved questions:** Confirm the physical interpretation of negative absorbance values and whether `SIGNAL_TYPE='absorbance'` is appropriate for the positive-only file. Decide whether the diffraction-grating channels with very low theoretical coverage should be omitted rather than renormalized. Reconcile generated outputs and staged/untracked files before committing. Remove or replace the duplicate notebook implementation only after verifying no interactive workflow depends on it.
- **Promote to project memory:** Document that `muestras_etiquetadas_UC_UAI_positivas.csv` is segmented, not continuous; the active loader must not require 800–1300 endpoint coverage or interpolate across gaps. Document that the notebook must reload the shared module after edits to avoid stale kernel definitions. Document that filter constants are authoritative from the supplied table.

### 5. WHAT COULD GO WRONG

- **Known bugs or issues:** The notebook's first cell still contains an older `load_sources` implementation with the obsolete full-range check; running or modifying it without understanding the later import can reintroduce the original error. The documentation says continuous 800–1300 coverage is required, which is false for the current segmented path. Generated `__pycache__` and result files appear in the working tree.
- **Edge cases to watch for:** A source table with no common spectral columns; fewer than three common columns; NaNs; duplicate `name` or wavenumber columns; gaps with only one point; filter bands located mostly outside measured segments; negative absorbance producing transmission above one; mismatched metadata and spectrum IDs; duplicate `sample_id` values.
- **Technical debt or shortcuts taken:** Segment detection uses a simple gap threshold based on the observed wavenumber spacing; it is adequate for the current blocks but not a general instrument-calibration model. Coverage is diagnosed and truncated bands are renormalized rather than excluded. The notebook duplicates module code.
- **Assumptions being made that could be wrong:** The CSV values are treated as absorbance unless `SIGNAL_TYPE` changes. `origen` is assumed to contain clean `UC`/`UAI` values. The Gaussian response and locally flat `I0` assumption are theoretical approximations, not measurements. The positive-only file is assumed to be the intended analysis input despite losing spectral columns that contain any negative value.

### 6. HOW TO THINK ABOUT THIS PROJECT

1. **Core architectural pattern/design philosophy:** A small reusable numerical pipeline sits behind an exploratory notebook. Data loading, optical simulation, feature generation, clustering, validation, and export are kept explicit and inspectable because this is a research workflow where assumptions must be visible and reproducible.
2. **Most common mistake:** Treating the segmented CSV as a continuous spectrum and interpolating across missing blocks, or accidentally running the stale notebook-local loader instead of the reloaded shared module.
3. **What should not be refactored yet:** Do not redesign the simulation into a framework or add abstractions around the two instrument designs. The current priority is validating physical assumptions and data handling; a larger refactor would obscure the experimental logic without improving results.

### 7. DO NOT TOUCH LIST

- Do NOT refactor stable analysis or simulation code without an explicit request.
- Do NOT restore the old 800–1300 continuous-range requirement for segmented input.
- Do NOT interpolate or extrapolate across absent spectral blocks.
- Do NOT remove `origen`, `name`, `species`, `isolate`, or other metadata while filtering spectral columns.
- Do NOT change filter constants without reconciling against the supplied filter table.
- Do NOT treat generated result files as source-of-truth code.
- Do NOT introduce new frameworks, libraries, or dependencies without asking.
- Do NOT commit, reset, or discard the user's working-tree changes unless explicitly instructed.

### 8. CONFIDENCE & FRESHNESS

- **Project identity:** ✅ HIGH — verified from README and repository structure.
- **Repository state:** ✅ HIGH — verified with `git status`, `git log -5`, and current file inventory on 16 Oct 2026.
- **Simulation architecture:** ✅ HIGH — verified from the module, notebook import path, and successful focused execution.
- **Segmented-data behavior:** ✅ HIGH — verified with 20 samples, 194 common columns, 10 UC/10 UAI, and 10 filter outputs.
- **Filter constants:** ✅ HIGH — verified against the supplied table and an executable assertion.
- **Documentation consistency:** ⚠️ MEDIUM — README/LEEME content is partly stale relative to segmented support and current CSV paths.
- **Physical validity of negative absorbance handling:** ❓ LOW — requires domain decision or calibration evidence.
- **Experimental performance conclusions:** ❓ LOW — no prototype calibration or independent experimental validation is present.

---

## RESUME PROMPT

Read the continuation document at `C:\Users\iancr\TID_S2_2026\preliminares\bacterias-uai\AI_Continuation_Document-16Oct2026-0010.md` in full before doing anything else.

There are no project memory files listed in Section 1, but verify that no new `CLAUDE.md`, `AGENTS.md`, `.cursorrules`, `.cursor/rules`, or `copilot-instructions.md` has appeared before proceeding.

Ground yourself before trusting the document: run `git status --short --branch` and `git log -5 --oneline --decorate`, inspect the current files, compare reality against Section 2, and report any drift to the user. Verify every item marked ❓ LOW before relying on it.

Summarize your understanding of the current project state in 3–5 sentences. Then state the next action you will take based on the USER DIRECTIVE below. Ask clarification questions only if something genuinely blocks execution. Then begin working.

---
USER DIRECTIVE: none provided.

Analyze the project state, propose the single most strategic next action with
brief reasoning — or ask the user what they want to work on — and wait for
confirmation before proceeding.
---
