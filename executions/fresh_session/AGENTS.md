# Standing instructions — Business Analytics tennis project

1. **Data scope and raw-data protection**
   - Use `data/raw/tennis_points_pseudonymized.csv` as the dataset for this project.
   - Never modify any file in `data/raw/`.
   - Do not access the original dataset outside the project folder.

2. **File organization**
   - Save transformed datasets in `data/derived/`.
   - Save analysis scripts in `src/` with numeric prefixes, using the convention `NN_short_name.py` (for example, `01_inspect_data.py`, `02_build_features.py`).
   - Save all tables and figures in `results/`.

3. **Audit trail and reporting**
   - After any filter, merge or drop, print the number of rows before and after and state the reason for the change.
   - Every number in a write-up must be traceable to a saved result file in `results/` and to the numbered script in `src/` that produced it. Name both in the write-up.
   - Record actual agent errors, the checks that detected them, and the corrections in `mistakes.md`. Distinguish source-data problems from agent mistakes, and do not invent entries.
   - List every analysis choice you make.
   - Record the model name and version and the relevant prompts for every model call; also log the model output. Fix random seeds wherever randomness is used.

4. **Analysis discipline**
   - Follow `plan.md`. Propose changes to `plan.md` before implementing them; do not change it silently.
   - Use only information available before each prediction. Do not use future or post-outcome information as predictors.
   - Do not make causal claims from this predictive analysis. Say "I am not sure" when you are not sure.

5. **Language**
   - Write all project files in English.
