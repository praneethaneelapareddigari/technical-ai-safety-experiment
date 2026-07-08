# src/

Reserved for shared utilities used across multiple top-level packages
(`defenses/`, `evaluation/`, `models/`, `datasets/`) once enough
duplication accumulates to justify extracting it. Currently empty --
each package is still self-contained enough that a premature shared
`src/` layer would add indirection without paying for itself. Revisit
this once (for example) attack-template rendering logic in `attacks/` and
`datasets/generate_dataset.py` start duplicating string-manipulation code.
