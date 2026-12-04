# Recorded environment — comparison workspace

The comparison run did **not** save an environment file of its own. This is
recorded as a gap rather than reconstructed as if it had been captured at run
time.

What is available:

- The interpreter and packages present in the comparison workspace's virtual
  environment, read at assembly time (2026-12-02):

| Item | Value |
|---|---|
| Python | 3.14.6 |
| Platform | macOS-26.6.2-arm64-arm-64bit-Mach-O |
| pandas | 3.1.2 |
| NumPy | 2.5.5 |
| SciPy | not installed in that environment |
| scikit-learn | not installed in that environment |

- The comparison code imports neither SciPy nor scikit-learn
  (`comparison/src/*.py`), so their absence does not affect it. The only
  third-party imports are pandas, NumPy and, for the Excel evidence step,
  `openpyxl`.
- The versions each execution recorded for itself are in the three sibling
  files, and the comparison reports them per run in
  `comparison/results/comparison/provenance.csv`.

Caveat stated explicitly: the values above describe the environment found in
the comparison workspace at assembly time. No file saved during the comparison
run attests to them, and no claim is made that they were constant throughout
that run.
