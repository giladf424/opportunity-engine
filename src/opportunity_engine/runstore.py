"""Reading and writing the run folder."""

from collections.abc import Iterable
from datetime import UTC, datetime
from pathlib import Path

import yaml
from pydantic import BaseModel, TypeAdapter

from opportunity_engine.config import RunConfig, SectorConfig, config_hash
from opportunity_engine.models import OpportunityCard, RunUsage

CONFIG_FILE = "config.yaml"
QUERIES_FILE = "01_queries.jsonl"
PAGES_FILE = "02_pages.jsonl"
STATEMENTS_FILE = "03_statements.jsonl"
CLUSTERS_FILE = "04_clusters.jsonl"
FIT_FILE = "05_fit.jsonl"
PASS2_QUERIES_FILE = "06_pass2_queries.jsonl"
PASS2_PAGES_FILE = "06_pass2_pages.jsonl"
NOTES_FILE = "07_notes.jsonl"
CHECKS_FILE = "07_checks.jsonl"
CANDIDATES_FILE = "08_candidates.jsonl"
CARDS_FILE = "cards.json"
SUMMARY_FILE = "summary.md"
USAGE_FILE = "usage.json"
DIAGNOSTICS_FILE = "diagnostics.json"
MATCHES_FILE = "eval/matches.yaml"
REVIEW_FILE = "eval/review.yaml"
CONSISTENCY_FILE = "eval/consistency.yaml"
EVALUATION_FILE = "eval/evaluation.json"
EVALUATION_SUMMARY_FILE = "eval/evaluation.md"

_CARDS = TypeAdapter(list[OpportunityCard])


def new_run_id(now: datetime | None = None) -> str:
    """Return a run id made of the UTC date and time, for example `20261116-153000`."""
    moment = now if now is not None else datetime.now(UTC)
    return moment.astimezone(UTC).strftime("%Y%m%d-%H%M%S")


class RunStore:
    """The folder of one run: `runs_dir/<run_id>/`."""

    def __init__(self, runs_dir: Path, run_id: str) -> None:
        self.run_id = run_id
        self.path = runs_dir / run_id

    @classmethod
    def create(cls, runs_dir: Path, run_id: str) -> "RunStore":
        """Create the folder of a new run. An existing folder raises FileExistsError."""
        store = cls(runs_dir, run_id)
        store.path.mkdir(parents=True, exist_ok=False)
        return store

    @classmethod
    def open(cls, runs_dir: Path, run_id: str) -> "RunStore":
        """Open the folder of an existing run. A missing folder raises FileNotFoundError."""
        store = cls(runs_dir, run_id)
        if not store.path.is_dir():
            raise FileNotFoundError(f"run folder not found: {store.path}")
        return store

    def _write(self, name: str, text: str) -> None:
        target = self.path / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text, encoding="utf-8")

    def has(self, name: str) -> bool:
        """Return True when the run folder holds the file."""
        return (self.path / name).is_file()

    def _read(self, name: str) -> str:
        return (self.path / name).read_text(encoding="utf-8")

    def write_config(self, run: RunConfig, sector: SectorConfig) -> None:
        """Write the snapshot of the run config and the sector config, with their hash."""
        snapshot = {
            "config_hash": config_hash(run, sector),
            "run": run.model_dump(mode="json"),
            "sector": sector.model_dump(mode="json"),
        }
        self._write(CONFIG_FILE, yaml.safe_dump(snapshot, sort_keys=False))

    def read_config(self) -> tuple[RunConfig, SectorConfig]:
        """Read the run config and the sector config from the snapshot."""
        snapshot = yaml.safe_load(self._read(CONFIG_FILE))
        run = RunConfig.model_validate(snapshot["run"])
        sector = SectorConfig.model_validate(snapshot["sector"])
        return run, sector

    def write_jsonl(self, name: str, items: Iterable[BaseModel]) -> None:
        """Write one model per line."""
        self._write(name, "".join(item.model_dump_json() + "\n" for item in items))

    def read_jsonl[T: BaseModel](self, name: str, model_type: type[T]) -> list[T]:
        """Read a file written by `write_jsonl` back into models."""
        lines = self._read(name).splitlines()
        return [model_type.model_validate_json(line) for line in lines if line.strip()]

    def write_json(self, name: str, model: BaseModel) -> None:
        """Write one model as an indented JSON file."""
        self._write(name, model.model_dump_json(indent=2) + "\n")

    def read_json[T: BaseModel](self, name: str, model_type: type[T]) -> T:
        """Read a file written by `write_json` back into a model."""
        return model_type.model_validate_json(self._read(name))

    def write_yaml(self, name: str, model: BaseModel) -> None:
        """Write one model as a YAML file that a person can edit."""
        text = yaml.safe_dump(
            model.model_dump(mode="json"), sort_keys=False, allow_unicode=True, width=100
        )
        self._write(name, text)

    def read_yaml[T: BaseModel](self, name: str, model_type: type[T]) -> T:
        """Read a file written by `write_yaml` back into a model."""
        return model_type.model_validate(yaml.safe_load(self._read(name)))

    def write_text(self, name: str, text: str) -> None:
        """Write a text file."""
        self._write(name, text)

    def write_cards(self, cards: list[OpportunityCard]) -> None:
        """Write the ranked cards as one JSON array."""
        self._write(CARDS_FILE, _CARDS.dump_json(cards, indent=2).decode() + "\n")

    def read_cards(self) -> list[OpportunityCard]:
        """Read the ranked cards."""
        return _CARDS.validate_json(self._read(CARDS_FILE))

    def write_summary(self, text: str) -> None:
        """Write the readable summary."""
        self._write(SUMMARY_FILE, text)

    def write_usage(self, usage: RunUsage) -> None:
        """Write the usage per stage."""
        self.write_json(USAGE_FILE, usage)

    def read_usage(self) -> RunUsage:
        """Read the usage per stage."""
        return self.read_json(USAGE_FILE, RunUsage)
