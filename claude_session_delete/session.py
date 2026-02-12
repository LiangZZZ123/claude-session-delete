"""Core session management logic."""

import json
import shutil
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Optional


@dataclass
class SessionInfo:
    """Information about a Claude Code session."""
    session_id: str
    file_path: Path
    project_path: str
    timestamp: datetime
    initial_prompt: str
    file_size: int

    def __str__(self) -> str:
        prompt_preview = self.initial_prompt[:50] + "..." if len(self.initial_prompt) > 50 else self.initial_prompt
        return f"{self.timestamp.strftime('%Y-%m-%d %H:%M')} | {self.session_id[:8]}... | {prompt_preview}"


def get_claude_projects_dir() -> Path:
    """Get the ~/.claude/projects directory path."""
    return Path.home() / ".claude" / "projects"


def decode_project_path(encoded: str) -> str:
    """Decode an encoded project directory name back to original path."""
    # C--Users-username-Desktop-projects -> C:\Users\username\Desktop\projects
    if encoded.startswith("c--") or encoded.startswith("C--"):
        # Windows path
        parts = encoded.split("-")
        return parts[0] + ":\\" + "\\".join(parts[1:])
    return encoded.replace("-", "/")


def parse_session_file(file_path: Path) -> Optional[SessionInfo]:
    """Parse a .jsonl session file to extract metadata."""
    try:
        session_id = file_path.stem
        file_size = file_path.stat().st_size

        timestamp = None
        initial_prompt = ""
        project_path = ""

        with open(file_path, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                try:
                    data = json.loads(line)

                    # Extract cwd (project path) from any message
                    if not project_path and "cwd" in data:
                        project_path = data["cwd"]

                    # Look for the first user message
                    if data.get("type") == "user" and "message" in data:
                        msg = data["message"]
                        if msg.get("role") == "user":
                            content = msg.get("content", "")
                            # Handle content as string or list of objects
                            if isinstance(content, str) and content:
                                initial_prompt = content
                            elif isinstance(content, list):
                                # Extract text from content blocks
                                texts = []
                                for block in content:
                                    if isinstance(block, dict) and block.get("type") == "text":
                                        text = block.get("text", "")
                                        # Skip IDE context tags
                                        if not text.startswith("<ide_"):
                                            texts.append(text)
                                if texts:
                                    initial_prompt = texts[0][:200]  # First meaningful text, truncated

                            if initial_prompt and "timestamp" in data:
                                ts = datetime.fromisoformat(data["timestamp"].replace("Z", "+00:00"))
                                # Convert to naive datetime for consistent comparison
                                timestamp = ts.replace(tzinfo=None) if ts.tzinfo else ts
                            if initial_prompt:
                                break
                except json.JSONDecodeError:
                    continue

        if not timestamp:
            # Fallback to file modification time
            timestamp = datetime.fromtimestamp(file_path.stat().st_mtime)

        if not initial_prompt:
            initial_prompt = "(no prompt found)"

        if not project_path:
            # Fallback to decoded directory name
            project_path = decode_project_path(file_path.parent.name)

        return SessionInfo(
            session_id=session_id,
            file_path=file_path,
            project_path=project_path,
            timestamp=timestamp,
            initial_prompt=initial_prompt,
            file_size=file_size,
        )
    except Exception as e:
        print(f"Warning: Failed to parse {file_path}: {e}")
        return None


def scan_all_sessions() -> list[SessionInfo]:
    """Scan all project directories for session files."""
    projects_dir = get_claude_projects_dir()
    sessions = []

    if not projects_dir.exists():
        return sessions

    for project_dir in projects_dir.iterdir():
        if not project_dir.is_dir():
            continue

        for session_file in project_dir.glob("*.jsonl"):
            # Skip subagent files (they're in subdirectories)
            if session_file.parent != project_dir:
                continue

            session = parse_session_file(session_file)
            if session:
                sessions.append(session)

    # Sort by timestamp, newest first
    sessions.sort(key=lambda s: s.timestamp, reverse=True)
    return sessions


def delete_session(session: SessionInfo) -> bool:
    """Delete a session file and its subagent directory if exists."""
    try:
        # Delete the session file
        session.file_path.unlink()

        # Delete associated subagent directory if it exists
        subagent_dir = session.file_path.parent / session.session_id
        if subagent_dir.exists() and subagent_dir.is_dir():
            shutil.rmtree(subagent_dir)

        # Remove from history.jsonl
        remove_from_history(session.session_id)

        return True
    except Exception as e:
        print(f"Error deleting session: {e}")
        return False


def remove_from_history(session_id: str) -> None:
    """Remove a session entry from history.jsonl."""
    history_file = Path.home() / ".claude" / "history.jsonl"

    if not history_file.exists():
        return

    try:
        # Read all lines
        lines = []
        with open(history_file, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                try:
                    data = json.loads(line)
                    # Keep lines that don't match the session_id
                    if data.get("sessionId") != session_id:
                        lines.append(line)
                except json.JSONDecodeError:
                    lines.append(line)

        # Write back the filtered lines
        with open(history_file, "w", encoding="utf-8") as f:
            for line in lines:
                f.write(line + "\n")
    except Exception as e:
        print(f"Warning: Failed to update history.jsonl: {e}")


def find_session_by_id(session_id: str) -> Optional[SessionInfo]:
    """Find a session by its ID (full or partial)."""
    sessions = scan_all_sessions()
    for session in sessions:
        if session.session_id == session_id or session.session_id.startswith(session_id):
            return session
    return None


def search_sessions(keyword: str) -> list[SessionInfo]:
    """Search sessions by keyword in prompt or project path."""
    sessions = scan_all_sessions()
    keyword_lower = keyword.lower()
    return [
        s for s in sessions
        if keyword_lower in s.initial_prompt.lower() or keyword_lower in s.project_path.lower()
    ]


def cleanup_history() -> int:
    """Remove orphaned entries from history.jsonl that no longer have session files."""
    history_file = Path.home() / ".claude" / "history.jsonl"

    if not history_file.exists():
        return 0

    # Get all valid session IDs
    valid_sessions = {s.session_id for s in scan_all_sessions()}

    try:
        # Read all lines
        lines = []
        removed_count = 0

        with open(history_file, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                try:
                    data = json.loads(line)
                    session_id = data.get("sessionId")
                    # Keep lines that have valid session files
                    if session_id in valid_sessions:
                        lines.append(line)
                    else:
                        removed_count += 1
                except json.JSONDecodeError:
                    lines.append(line)

        # Write back the filtered lines
        with open(history_file, "w", encoding="utf-8") as f:
            for line in lines:
                f.write(line + "\n")

        return removed_count
    except Exception as e:
        print(f"Error cleaning up history: {e}")
        return 0
