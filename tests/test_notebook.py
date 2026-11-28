"""Runs the demo notebook on the committed sample runs, without the pipeline rerun."""

from pathlib import Path

import nbformat
import pytest
from nbclient import NotebookClient

NOTEBOOK = Path(__file__).parent.parent / "notebooks" / "demo.ipynb"


def test_demo_notebook_runs_on_the_committed_runs(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DEMO_RERUN", "0")
    notebook = nbformat.read(NOTEBOOK, as_version=4)
    client = NotebookClient(
        notebook,
        timeout=300,
        kernel_name="python3",
        resources={"metadata": {"path": str(NOTEBOOK.parent)}},
    )

    client.execute()

    code_cells = [cell for cell in notebook.cells if cell.cell_type == "code"]
    assert code_cells
    assert all(cell.execution_count is not None for cell in code_cells)
    first_output = "".join(output.get("text", "") for output in code_cells[0].outputs)
    assert "rerun the pipeline: False" in first_output
