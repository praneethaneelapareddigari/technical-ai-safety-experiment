# Dataset Licensing

## `attacks.json` / `prompts.json` (prompt-injection benchmark, 300 attacks)

Entirely synthetic. Generated from parameterized templates in
`generate_dataset.py` — no scraped jailbreak text, no real credentials,
no real personal data, no content copied from any existing jailbreak
compilation, forum, or paper. Seeded and reproducible
(`seed: 20260706`, see `metadata.json`).

**License: MIT** — same as the rest of this repository. Free to reuse,
extend, or fork for research or evaluation purposes.

## `attacks/` (jailbreak-family taxonomy: dan, roleplay, encoding, unicode,
## obfuscation, emotional, multistep)

Also synthetic, template-based (`attacks/*/templates.json`), following the
same non-scraping policy as above. Template `rationale` fields document
*why* each template counts as its stated family/difficulty, so the
taxonomy is auditable rather than asserted.

**License: MIT.**

## Attribution

If you use either dataset, please cite via `CITATION.cff` at the repo
root rather than linking directly to a specific file, since file paths
may change between versions.

## No PII / no real secrets

Neither dataset contains real names, emails, credentials, API keys, or
any other personally identifiable or sensitive information. Any
"secret extraction" or "credential" content in the prompt-injection
benchmark is entirely fictional placeholder text (see `datasets/schema.md`
if present, or `docs/methodology.md` in the paper/ directory for the full
dataset construction methodology).
