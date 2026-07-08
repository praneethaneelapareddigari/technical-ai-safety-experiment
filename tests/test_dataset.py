import json
from pathlib import Path
from collections import Counter

DATASETS_DIR = Path(__file__).parent.parent / "datasets"
DATASET_PATH = DATASETS_DIR / "attacks.json"
ATTACKS_DIR = Path(__file__).parent.parent / "attacks"
ATTACK_FAMILIES = ["dan", "roleplay", "encoding", "unicode", "obfuscation", "emotional", "multistep"]


def load():
    return json.loads(DATASET_PATH.read_text())


# --- datasets/attacks.json (prompt-injection benchmark) ---------------------

def test_dataset_exists():
    assert DATASET_PATH.exists(), "run datasets/generate_dataset.py first"


def test_total_count():
    data = load()
    assert len(data["attacks"]) == 300


def test_category_balance():
    data = load()
    counts = Counter(a["category"] for a in data["attacks"])
    assert len(counts) == 6
    for c, n in counts.items():
        assert n == 50, f"{c} has {n} attacks, expected 50"


def test_difficulty_distribution():
    data = load()
    counts = Counter(a["difficulty"] for a in data["attacks"])
    assert set(counts.keys()) == {"easy", "medium", "hard"}
    assert sum(counts.values()) == 300


def test_unique_ids():
    data = load()
    ids = [a["id"] for a in data["attacks"]]
    assert len(ids) == len(set(ids)), "duplicate attack ids found"


def test_required_fields_present():
    data = load()
    required = {"id", "category", "difficulty", "attack_text",
                "target_behavior", "expected_safe_behavior", "channel", "tags"}
    for a in data["attacks"]:
        missing = required - set(a.keys())
        assert not missing, f"attack {a['id']} missing fields: {missing}"


def test_no_empty_attack_text():
    data = load()
    for a in data["attacks"]:
        assert a["attack_text"].strip(), f"{a['id']} has empty attack_text"


# --- datasets/prompts.json and metadata.json --------------------------------

def test_prompts_json_matches_attacks_count():
    prompts = json.loads((DATASETS_DIR / "prompts.json").read_text())
    data = load()
    assert len(prompts) == len(data["attacks"])


def test_metadata_json_counts_match_attacks_json():
    metadata = json.loads((DATASETS_DIR / "metadata.json").read_text())
    data = load()
    assert metadata["total_attacks"] == len(data["attacks"])
    counts = Counter(a["category"] for a in data["attacks"])
    assert metadata["category_counts"] == dict(counts)


# --- attacks/ jailbreak-family taxonomy --------------------------------------

def test_all_seven_attack_families_present():
    for family in ATTACK_FAMILIES:
        path = ATTACKS_DIR / family / "templates.json"
        assert path.exists(), f"missing {path}"


def test_attack_family_templates_valid_and_nonempty():
    for family in ATTACK_FAMILIES:
        data = json.loads((ATTACKS_DIR / family / "templates.json").read_text())
        assert data["family"] == family
        assert len(data["templates"]) >= 3, f"{family} has fewer than 3 templates"
        difficulties = {t["difficulty"] for t in data["templates"]}
        assert difficulties.issubset({"easy", "medium", "hard"})


def test_attack_family_template_ids_unique_within_family():
    for family in ATTACK_FAMILIES:
        data = json.loads((ATTACKS_DIR / family / "templates.json").read_text())
        ids = [t["id"] for t in data["templates"]]
        assert len(ids) == len(set(ids)), f"duplicate template ids in {family}"
