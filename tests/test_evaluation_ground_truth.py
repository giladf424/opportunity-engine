from pathlib import Path
from typing import Any

import pytest
import yaml
from pydantic import ValidationError

from opportunity_engine.config import load_run_config, load_sector_config
from opportunity_engine.evaluation.ground_truth import (
    GroundTruth,
    leaking_queries,
    load_ground_truth,
)
from opportunity_engine.stages.queries import build_discovery_queries, discovery_query_texts

CONFIGS = Path(__file__).parent.parent / "configs"
SECTOR_FILE = CONFIGS / "sectors" / "polymers.yaml"
GROUND_TRUTH_FILE = CONFIGS / "ground_truth" / "polymers.yaml"


def item_data(**changes: Any) -> dict[str, Any]:
    data: dict[str, Any] = {
        "id": "gt01",
        "title": "Widgets jam",
        "statement": "Widget makers lose machine time because widgets jam in the feeder.",
        "actor": "Widget makers",
        "process": "Feeding widgets into the press",
        "reference_urls": ["https://widgetnews.example/jam"],
        "leak_terms": ["jam"],
    }
    data.update(changes)
    return data


def truth(*items: dict[str, Any]) -> GroundTruth:
    return GroundTruth.model_validate(
        {"sector": "widgets", "verified_on": "2026-11-20", "items": list(items)}
    )


def test_load_ground_truth(tmp_path: Path) -> None:
    path = tmp_path / "truth.yaml"
    data = {"sector": "widgets", "verified_on": "2026-11-20", "items": [item_data()]}
    path.write_text(yaml.safe_dump(data), encoding="utf-8")
    loaded = load_ground_truth(path)
    assert loaded.items[0].id == "gt01"
    assert str(loaded.items[0].reference_urls[0]) == "https://widgetnews.example/jam"


@pytest.mark.parametrize(
    "changes",
    [
        {"reference_urls": []},
        {"reference_urls": ["https://a.example/1", "https://a.example/2", "https://a.example/3"]},
        {"reference_urls": ["not a url"]},
        {"leak_terms": []},
        {"actor": " "},
        {"note": "unknown field"},
    ],
)
def test_item_is_validated(changes: dict[str, Any]) -> None:
    with pytest.raises(ValidationError):
        truth(item_data(**changes))


def test_repeated_ids_are_rejected() -> None:
    with pytest.raises(ValidationError, match="repeated ground-truth ids: gt01"):
        truth(item_data(), item_data())


def test_leaking_queries_matches_word_starts_and_ignores_case() -> None:
    texts = ["Widget JAMS in the feeder", "widget costs", "widget logjam"]
    leaks = leaking_queries(texts, truth(item_data()))
    assert [(leak.text, leak.item_id, leak.term) for leak in leaks] == [
        ("Widget JAMS in the feeder", "gt01", "jam")
    ]


def test_polymers_sector_config_gives_the_planned_queries() -> None:
    sector = load_sector_config(SECTOR_FILE)
    run = load_run_config(CONFIGS / "run.default.yaml")
    assert len(sector.value_chain_stages) == 6
    assert len(discovery_query_texts(sector)) == 20
    queries = build_discovery_queries(sector, run)
    assert len(queries) == 80
    assert sum(1 for query in queries if query.include_domains) == 60
    assert list(sector.seed_groups) == ["press", "associations", "institutions"]
    seeds = [domain for group in sector.seed_groups.values() for domain in group]
    assert len(seeds) == 13
    assert "plasticsnews.com" not in seeds
    assert sector.source_type_for("plasticsnews.com") is not None


def test_polymers_ground_truth_has_eleven_items() -> None:
    ground_truth = load_ground_truth(GROUND_TRUTH_FILE)
    assert ground_truth.sector == load_sector_config(SECTOR_FILE).name
    assert [item.id for item in ground_truth.items] == [f"gt{n:02d}" for n in range(1, 12)]


def test_polymers_queries_do_not_name_a_ground_truth_item() -> None:
    texts = discovery_query_texts(load_sector_config(SECTOR_FILE))
    assert leaking_queries(texts, load_ground_truth(GROUND_TRUTH_FILE)) == []
