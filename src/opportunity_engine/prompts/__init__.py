"""System prompts of the LLM stages, one Markdown file per stage."""

from importlib.resources import files


def load_prompt(name: str) -> str:
    """Return the text of the prompt file `<name>.md` in this package."""
    return files(__package__).joinpath(f"{name}.md").read_text(encoding="utf-8")
