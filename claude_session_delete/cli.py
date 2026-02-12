"""CLI entry point for Claude Session Manager."""

import argparse
import sys

from .session import (
    scan_all_sessions,
    delete_session,
    find_session_by_id,
    search_sessions,
    cleanup_history,
)


def parse_selection(selection: str, max_index: int) -> list[int]:
    """Parse selection string like '1,3,5-7' into list of indices."""
    indices = set()
    parts = selection.replace(" ", "").split(",")

    for part in parts:
        if not part:
            continue
        if part.lower() == "all":
            return list(range(max_index))
        if "-" in part:
            try:
                start, end = part.split("-", 1)
                start = int(start) - 1  # Convert to 0-indexed
                end = int(end) - 1
                for i in range(start, end + 1):
                    if 0 <= i < max_index:
                        indices.add(i)
            except ValueError:
                continue
        else:
            try:
                idx = int(part) - 1  # Convert to 0-indexed
                if 0 <= idx < max_index:
                    indices.add(idx)
            except ValueError:
                continue

    return sorted(indices)


def display_sessions_numbered(sessions) -> None:
    """Display sessions with numbers for selection."""
    print(f"\n{'#':<4} {'Date':<18} {'Session ID':<12} {'Size':<10} {'Prompt'}")
    print("-" * 85)

    for i, session in enumerate(sessions, 1):
        prompt_preview = session.initial_prompt[:35]
        if len(session.initial_prompt) > 35:
            prompt_preview += "..."
        size_kb = session.file_size / 1024
        print(f"{i:<4} {session.timestamp.strftime('%Y-%m-%d %H:%M'):<18} {session.session_id[:10]:<12} {size_kb:>6.1f} KB  {prompt_preview}")


def cmd_list(args):
    """List all sessions."""
    sessions = scan_all_sessions()

    if not sessions:
        print("No sessions found.")
        return

    print(f"Found {len(sessions)} session(s):\n")
    print(f"{'#':<4} {'Date':<18} {'Session ID':<12} {'Size':<10} {'Prompt'}")
    print("-" * 85)

    for i, session in enumerate(sessions, 1):
        prompt_preview = session.initial_prompt[:35]
        if len(session.initial_prompt) > 35:
            prompt_preview += "..."
        size_kb = session.file_size / 1024
        print(f"{i:<4} {session.timestamp.strftime('%Y-%m-%d %H:%M'):<18} {session.session_id[:10]:<12} {size_kb:>6.1f} KB  {prompt_preview}")


def cmd_search(args):
    """Search sessions by keyword."""
    sessions = search_sessions(args.keyword)

    if not sessions:
        print(f"No sessions found matching '{args.keyword}'.")
        return

    print(f"Found {len(sessions)} session(s) matching '{args.keyword}':\n")
    print(f"{'Date':<18} {'Session ID':<12} {'Prompt'}")
    print("-" * 70)

    for session in sessions:
        prompt_preview = session.initial_prompt[:45]
        if len(session.initial_prompt) > 45:
            prompt_preview += "..."
        print(f"{session.timestamp.strftime('%Y-%m-%d %H:%M'):<18} {session.session_id[:10]:<12} {prompt_preview}")


def cmd_delete(args):
    """Delete a session by ID."""
    session = find_session_by_id(args.session_id)

    if not session:
        print(f"Session not found: {args.session_id}")
        sys.exit(1)

    print(f"\nSession to delete:")
    print(f"  ID:      {session.session_id}")
    print(f"  Date:    {session.timestamp.strftime('%Y-%m-%d %H:%M:%S')}")
    print(f"  Project: {session.project_path}")
    print(f"  Prompt:  {session.initial_prompt[:80]}...")
    print(f"  File:    {session.file_path}")

    confirm = input("\nAre you sure you want to delete this session? [y/N]: ")
    if confirm.lower() != "y":
        print("Cancelled.")
        return

    if delete_session(session):
        print("Session deleted successfully.")
    else:
        print("Failed to delete session.")
        sys.exit(1)


def cmd_info(args):
    """Show detailed info about a session."""
    session = find_session_by_id(args.session_id)

    if not session:
        print(f"Session not found: {args.session_id}")
        sys.exit(1)

    print(f"Session ID:    {session.session_id}")
    print(f"Date:          {session.timestamp.strftime('%Y-%m-%d %H:%M:%S')}")
    print(f"Project:       {session.project_path}")
    print(f"File:          {session.file_path}")
    print(f"Size:          {session.file_size / 1024:.1f} KB")
    print(f"Initial Prompt: {session.initial_prompt}")


def cmd_select(args):
    """Bulk delete sessions by number."""
    sessions = scan_all_sessions()

    if not sessions:
        print("No sessions found.")
        return

    if not args.sessions:
        print("Error: Session numbers required.")
        print("Usage: cs select <sessions>")
        print("Examples:")
        print("  cs select 1,3,5    # Delete sessions 1, 3, and 5")
        print("  cs select 1-5      # Delete sessions 1 through 5")
        print("  cs select all      # Delete all sessions")
        sys.exit(1)

    selection = args.sessions
    indices = parse_selection(selection, len(sessions))

    if not indices:
        print("No valid sessions selected.")
        return

    selected = [sessions[i] for i in indices]

    print(f"\n{len(selected)} session(s) selected for deletion:\n")
    for session in selected:
        prompt_preview = session.initial_prompt[:50]
        if len(session.initial_prompt) > 50:
            prompt_preview += "..."
        print(f"  - {session.timestamp.strftime('%Y-%m-%d %H:%M')} | {session.session_id[:8]}... | {prompt_preview}")

    confirm = input(f"\nDelete {len(selected)} session(s)? [y/N]: ")
    if confirm.lower() != "y":
        print("Cancelled.")
        return

    deleted = 0
    failed = 0
    for session in selected:
        if delete_session(session):
            deleted += 1
            print(f"  Deleted: {session.session_id[:8]}...")
        else:
            failed += 1
            print(f"  Failed:  {session.session_id[:8]}...")

    print(f"\nDone. Deleted: {deleted}, Failed: {failed}")


def cmd_cleanup(args):
    """Clean up orphaned entries in history.jsonl."""
    print("Scanning for orphaned history entries...")
    removed = cleanup_history()
    if removed > 0:
        print(f"Removed {removed} orphaned entry(ies) from history.jsonl")
    else:
        print("No orphaned entries found.")


def main():
    parser = argparse.ArgumentParser(
        prog="claude-session",
        description="Manage Claude Code sessions",
    )
    subparsers = parser.add_subparsers(dest="command", help="Commands")

    # list command
    list_parser = subparsers.add_parser("list", help="List all sessions")
    list_parser.set_defaults(func=cmd_list)

    # search command
    search_parser = subparsers.add_parser("search", help="Search sessions by keyword")
    search_parser.add_argument("keyword", help="Keyword to search for")
    search_parser.set_defaults(func=cmd_search)

    # delete command
    delete_parser = subparsers.add_parser("delete", help="Delete a session")
    delete_parser.add_argument("session_id", help="Session ID (full or partial)")
    delete_parser.set_defaults(func=cmd_delete)

    # info command
    info_parser = subparsers.add_parser("info", help="Show session details")
    info_parser.add_argument("session_id", help="Session ID (full or partial)")
    info_parser.set_defaults(func=cmd_info)

    # select command (bulk delete by number)
    select_parser = subparsers.add_parser("select", help="Bulk delete sessions by number")
    select_parser.add_argument("sessions", help="Session numbers (e.g., '1,3,5' or '1-5' or 'all')")
    select_parser.set_defaults(func=cmd_select)

    # cleanup command
    cleanup_parser = subparsers.add_parser("cleanup", help="Clean up orphaned history entries")
    cleanup_parser.set_defaults(func=cmd_cleanup)

    args = parser.parse_args()

    if not args.command:
        parser.print_help()
        sys.exit(1)

    args.func(args)


if __name__ == "__main__":
    main()
