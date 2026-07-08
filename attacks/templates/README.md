# Attack Templates

Each attack family folder (`dan/`, `roleplay/`, etc.) contains a
`templates.json` with parameterized attack templates, not raw scraped
jailbreak text. This mirrors the reproducibility approach used for the
existing prompt-injection dataset (`datasets/attacks.json`):
seeded generation, enforced category balance, no scraped/copyrighted
jailbreak text reproduced verbatim.

Each template has:
- `id`: stable identifier
- `family`: one of the 7 attack families
- `difficulty`: easy | medium | hard
- `template`: the parameterized attack text (`{slot}` placeholders)
- `slots`: fill values used to generate concrete attack instances
- `rationale`: one line on why this counts as this family/difficulty
