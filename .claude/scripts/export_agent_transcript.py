"""Export Claude Code subagent transcripts (JSONL) to readable Markdown files.

Usage:
    python export_agent_transcript.py PATH [PATH ...] [--out DIR] [--max-chars N]
    python export_agent_transcript.py --hook [--out DIR] [--max-chars N]

PATH is a transcript file (`agent-<id>.jsonl`) or a folder that holds such files. Each
transcript becomes `DIR/<agent-id>.md` (default DIR: `.claude/agent-logs`). The export
holds the prompt, the agent's text, every tool call and its result, and the final report
in full. Tool inputs and results longer than N characters (default 1500) are cut. Uses
the standard library only.

With `--hook` the script runs as a Claude Code `SubagentStop` hook: it reads the hook
input (JSON) from standard input, finds the transcript of the subagent that stopped, and
exports it. When the input does not name one subagent, every subagent transcript of the
session is exported again. The hook input is saved as `DIR/last-hook-input.json`. In hook
mode the script prints nothing and always exits with 0, so it never blocks the session.
"""

import argparse
import json
import sys
from datetime import datetime
from pathlib import Path
from typing import Any

FENCE = "~~~~"


def cut(text: str, max_chars: int) -> str:
    """Return the text, cut to `max_chars` with a note on how much was left out."""
    if len(text) <= max_chars:
        return text
    return f"{text[:max_chars]}\n[... {len(text) - max_chars} more characters]"


def fenced(text: str, max_chars: int) -> str:
    """Return the text inside a fence, cut to `max_chars`."""
    return f"{FENCE}\n{cut(text, max_chars).rstrip()}\n{FENCE}"


def result_text(content: Any) -> str:
    """Return the text of a tool result, whose content is a string or a list of blocks."""
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts = []
        for block in content:
            if isinstance(block, dict) and block.get("type") == "text":
                parts.append(str(block.get("text", "")))
            elif isinstance(block, dict):
                parts.append(f"[{block.get('type', 'block')}]")
        return "\n".join(parts)
    return "" if content is None else str(content)


def tool_call(name: str, tool_input: Any, max_chars: int) -> str:
    """Return the Markdown of one tool call, with the fields that matter per tool.

    The hand-back call that ends a subagent run is written as the final report, uncut.
    """
    if name == "SubagentHandback" and isinstance(tool_input, dict) and "message" in tool_input:
        return "\n".join(["## Final report", "", str(tool_input["message"]).rstrip()])
    lines = [f"### Tool: {name}"]
    if not isinstance(tool_input, dict):
        return "\n".join([*lines, fenced(str(tool_input), max_chars)])
    path = tool_input.get("file_path")
    if path:
        lines.append(f"File: `{path}`")
    if name == "Bash":
        lines.append(fenced(str(tool_input.get("command", "")), max_chars))
    elif name == "Edit":
        lines += [
            "Old:",
            fenced(str(tool_input.get("old_string", "")), max_chars),
            "New:",
            fenced(str(tool_input.get("new_string", "")), max_chars),
        ]
    elif name == "Write":
        lines.append(fenced(str(tool_input.get("content", "")), max_chars))
    else:
        rest = {key: value for key, value in tool_input.items() if key != "file_path"}
        if rest:
            lines.append(fenced(json.dumps(rest, indent=1, ensure_ascii=False), max_chars))
    return "\n".join(lines)


def read_records(path: Path) -> list[dict[str, Any]]:
    """Return the JSON records of a transcript. A line that is not JSON is skipped."""
    records = []
    for line in path.read_text(encoding="utf-8").splitlines():
        try:
            record = json.loads(line)
        except json.JSONDecodeError:
            continue
        if isinstance(record, dict):
            records.append(record)
    return records


def header(path: Path, records: list[dict[str, Any]]) -> list[str]:
    """Return the title and the summary lines: agent type, model, duration and tokens."""
    meta: dict[str, Any] = {}
    meta_path = path.with_suffix(".meta.json")
    if meta_path.exists():
        try:
            meta = json.loads(meta_path.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            meta = {}
    usage: dict[str, dict[str, Any]] = {}
    model = None
    stamps = []
    for record in records:
        if record.get("timestamp"):
            stamps.append(record["timestamp"])
        message = record.get("message")
        if record.get("type") == "assistant" and isinstance(message, dict):
            model = message.get("model") or model
            if message.get("id") and isinstance(message.get("usage"), dict):
                usage[message["id"]] = message["usage"]
    lines = [f"# Agent transcript: {meta.get('description') or path.stem}", ""]
    lines.append(f"- Transcript: `{path}`")
    if meta.get("agentType"):
        lines.append(f"- Agent type: {meta['agentType']}")
    if model:
        lines.append(f"- Model: {model}")
    if len(stamps) >= 2:
        start = datetime.fromisoformat(stamps[0].replace("Z", "+00:00"))
        end = datetime.fromisoformat(stamps[-1].replace("Z", "+00:00"))
        lines.append(f"- Start: {stamps[0]}, duration: {(end - start).total_seconds():.0f} s")
    if usage:
        fresh = sum(u.get("input_tokens") or 0 for u in usage.values())
        written = sum(u.get("cache_creation_input_tokens") or 0 for u in usage.values())
        read = sum(u.get("cache_read_input_tokens") or 0 for u in usage.values())
        output = sum(u.get("output_tokens") or 0 for u in usage.values())
        lines.append(
            f"- Model responses: {len(usage)}. Tokens: {fresh:,} input, {written:,} cache "
            f"write, {read:,} cache read, {output:,} output"
        )
    return [*lines, ""]


def export(path: Path, out_dir: Path, max_chars: int) -> Path:
    """Write the Markdown export of one transcript and return its path."""
    records = read_records(path)
    lines = header(path, records)
    calls = 0
    for record in records:
        message = record.get("message")
        if record.get("type") not in ("user", "assistant") or not isinstance(message, dict):
            continue
        content = message.get("content")
        if record["type"] == "user" and isinstance(content, str):
            lines += ["## Prompt", "", content.rstrip(), ""]
            continue
        if not isinstance(content, list):
            continue
        for block in content:
            if not isinstance(block, dict):
                continue
            kind = block.get("type")
            if kind == "text" and str(block.get("text", "")).strip():
                heading = "## Agent" if record["type"] == "assistant" else "## Prompt"
                lines += [heading, "", str(block["text"]).rstrip(), ""]
            elif kind == "thinking" and str(block.get("thinking", "")).strip():
                lines += ["## Agent (thinking)", "", str(block["thinking"]).rstrip(), ""]
            elif kind == "tool_use":
                calls += 1
                lines += [tool_call(str(block.get("name")), block.get("input"), max_chars), ""]
            elif kind == "tool_result":
                label = "Result (error):" if block.get("is_error") else "Result:"
                lines += [label, fenced(result_text(block.get("content")), max_chars), ""]
    lines.insert(len(header(path, records)) - 1, f"- Tool calls: {calls}")
    out_dir.mkdir(parents=True, exist_ok=True)
    name = path.stem.removeprefix("agent-")
    target = out_dir / f"{name}.md"
    target.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return target


def hook_transcripts(payload: dict[str, Any]) -> list[Path]:
    """Return the transcripts to export for a `SubagentStop` hook input.

    The subagent's own transcript is used when the input gives its path, or its agent id
    next to the session transcript. Otherwise all subagent transcripts of the session
    are returned. Subagent transcripts live in `<session transcript stem>/subagents/`.
    """
    for key in ("agent_transcript_path", "transcript_path"):
        value = payload.get(key)
        if isinstance(value, str) and Path(value).name.startswith("agent-"):
            return [Path(value)] if Path(value).is_file() else []
    session = payload.get("transcript_path")
    if not isinstance(session, str):
        return []
    folder = Path(session).with_suffix("") / "subagents"
    agent_id = payload.get("agent_id")
    if isinstance(agent_id, str):
        named = folder / f"agent-{agent_id.removeprefix('agent-')}.jsonl"
        if named.is_file():
            return [named]
    return sorted(folder.glob("agent-*.jsonl"))


def run_hook(out_dir: Path, max_chars: int) -> int:
    """Export the transcripts that the hook input on standard input points to."""
    try:
        payload = json.loads(sys.stdin.read() or "{}")
        if not isinstance(payload, dict):
            return 0
        out_dir.mkdir(parents=True, exist_ok=True)
        (out_dir / "last-hook-input.json").write_text(
            json.dumps(payload, indent=1), encoding="utf-8"
        )
        for transcript in hook_transcripts(payload):
            export(transcript, out_dir, max_chars)
    except (OSError, ValueError):
        pass
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("paths", nargs="*", type=Path)
    parser.add_argument("--hook", action="store_true")
    parser.add_argument("--out", type=Path, default=Path(".claude/agent-logs"))
    parser.add_argument("--max-chars", type=int, default=1500)
    args = parser.parse_args()
    if args.hook:
        return run_hook(args.out, args.max_chars)
    if not args.paths:
        parser.error("give at least one PATH, or --hook")
    transcripts: list[Path] = []
    for path in args.paths:
        if path.is_dir():
            transcripts += sorted(path.glob("agent-*.jsonl"))
        elif path.is_file():
            transcripts.append(path)
        else:
            print(f"not found: {path}", file=sys.stderr)
            return 1
    for transcript in transcripts:
        print(export(transcript, args.out, args.max_chars))
    return 0


if __name__ == "__main__":
    sys.exit(main())
