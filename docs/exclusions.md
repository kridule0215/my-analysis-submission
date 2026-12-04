# Exclusions and file counts

This document records exactly what was copied, what was left out, and why. The
counts reconcile the four source projects to the 340 files in this submission.

---

## 1. Reconciliation

| Step | Files |
|---|---|
| Source projects, excluding environments/caches/metadata | 342 |
| − `executions/guided/.Rhistory` (empty) | −1 |
| − `comparison/results/comparison/.Rhistory` (empty) | −1 |
| − `executions/autonomous/mistakes_1.md` (later variant) | −1 |
| Subtotal copied from sources | 339 |
| + `pyproject.toml` duplicated at the submission root | +1 |
| **Files copied into the submission** | **340** |

Per bundle:

| Bundle | Source files | Copied |
|---|---|---|
| `executions/guided` | 144 | 143 |
| `executions/autonomous` | 65 | 64 |
| `executions/fresh_session` | 57 | 57 |
| `comparison` | 76 | 75 |
| root `pyproject.toml` | — | 1 |

---

## 2. Excluded by rule

Applied to all four source trees:

| Pattern | Reason |
|---|---|
| `.venv/` | Environment; not analysis content; large and machine-specific |
| `.git/` | Version-control internals, including history and configuration |
| `__pycache__/`, `*.pyc` | Bytecode caches |
| `.DS_Store` | Finder metadata |

These are the same categories the comparison's own manifest excludes, so the
historical manifests remain comparable.

---

## 3. Excluded by decision

### 3.1 `.Rhistory` (two empty files)

- `my-analysis/.Rhistory` — at the project root
- `my-analysis-comparison/results/comparison/.Rhistory`

Both are zero bytes. They are editor artefacts, not analysis evidence.

Only the first is inside the historical manifests' scope, and it is recorded
there: `before_manifest.csv` lists `guided,.Rhistory` with size 0, which is why
that manifest counts 144 guided files. Excluding it leaves 143 guided files, so
the historical manifests count 265 files while this submission contains 264
analysis files from the same three trees. The comparison `.Rhistory` is outside
the historical scope altogether, because the comparison workspace was never one
of the three projects those manifests cover.

The historical manifest is preserved unchanged. The difference is documented
here rather than hidden by deleting the row from the manifest.

### 3.2 `mistakes_1.md` (autonomous)

`my-analysis-autonomous/mistakes_1.md` was created on 2026-12-01, after the
comparison manifest was frozen on 2026-11-30 (which records 64 files for the
autonomous project, not 65).

It is a lightly edited variant of `mistakes.md`. The differences are stylistic
attribution phrases ("the agent's inspection of" instead of "inspecting") and one
phrase about the retention of `match_19`. It contains no additional error entry
and no corrected fact.

Decision: the submission includes `mistakes.md`, the version that the comparison
evidence and the frozen manifest refer to. Including both would present two
near-identical logs with no way for a reader to tell which is authoritative.
The later variant is not deleted from the source project and can be substituted
if preferred.

The included copies of `executions/guided/mistakes.md` and
`executions/fresh_session/mistakes.md` were reworded to remove first-person
voice; facts, numbers and paths are unchanged. That normalisation is documented
in `docs/path_adaptations.md` §4.1 and recorded in the assembly manifest with
status `adapted` and the original hash.

### 3.3 Not present in any source project, therefore not included

- Original, non-pseudonymised dataset.
- Credentials, tokens, shell history, personal configuration.
- An OpenCode configuration file (`opencode.json`, `.opencode/`). None was
  version-controlled; none is reconstructed.
- A rubric for the reflection. None exists in the four projects; see
  `docs/reflection_outline.md`.

---

## 4. Deliberately duplicated content

| Content | Copies | Reason |
|---|---|---|
| `data/raw/tennis_points_pseudonymized.csv` | 3 (one per bundle) | Each bundle must run standalone; a shared copy would require editing six scripts |
| `pyproject.toml` | 2 (bundle + root) | The bundle keeps its original project metadata; the root copy documents the submission-level dependencies |

All three raw copies share SHA-256
`534318d27751adc1579d420c7fe30dbce878151fa9d53620872a56ee870379b0`, verified at
assembly and recorded in `manifests/assembly_manifest.csv`.

---

## 5. Manifests

| Manifest | Status | Contents |
|---|---|---|
| `comparison/results/comparison/manifests/before_manifest.csv` | historical, unchanged | 265 files, 3 projects, original layout |
| `comparison/results/comparison/manifests/after_manifest.csv` | historical, unchanged | 265 files, identical to before |
| `manifests/source_snapshot.csv` | new | 342 source files with SHA-256, before assembly |
| `manifests/assembly_manifest.csv` | new | 357 files: 340 copied files with origin path and SHA-256, plus 17 files authored for the submission |

**Scope of the historical manifests.** `before_manifest.csv` and
`after_manifest.csv` cover only the three execution projects —
`my-analysis`, `my-analysis-autonomous` and `my-analysis-fresh-session`. The
comparison workspace is not in their scope, because the comparison was the thing
being checked, not a source. They record 265 files in total (guided 144,
autonomous 64, fresh 57), include the empty `.Rhistory` under the guided
results, and were frozen on 2026-11-30, before `mistakes_1.md` was added to the
autonomous project on 2026-12-01. Those three facts explain every difference
between the historical counts and this submission's counts.

The historical manifests describe the original four-project layout. They are not
rewritten to describe this submission. The assembly manifests describe this
submission and are separate files.

`assembly_manifest.csv` records, for every copied file, the destination path,
the origin path, the origin SHA-256 and the submitted SHA-256. Files whose
content was changed during assembly carry status `adapted`; all others carry
`identical`.

`assembly_manifest.csv` does not list itself (a file cannot contain its own
hash) and does not list
`comparison/results/comparison/verification/assembly/`, which is the output of
the assembly checker. Both exclusions are stated in the checker's output. The
total number of files in the submission is therefore 359.
