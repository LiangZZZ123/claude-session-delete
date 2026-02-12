# Claude Session Delete

A CLI tool to easily delete Claude Code sessions.

## Requirements

```text
python >= 3.9
```

## Installation

```bash
cd claude_session_delete
pip install -e .
```

## Usage

### List all sessions

```bash
cs list
```

Output:

```text
Found 11 session(s):

#    Date               Session ID   Size       Prompt
-------------------------------------------------------------------------------------
1    2026-02-12 03:40   979ee38a-d      8.7 KB  (no prompt found)
2    2026-02-11 19:42   b6ad147b-6    514.4 KB  i want to build a python plugin...
3    2026-02-11 09:13   60dfc690-c      6.9 KB  create hello.py
```

### Search sessions

```bash
cs search "hello"
```

### Show session details

```bash
cs info <session-id>
```

You can use a partial session ID:

```bash
cs info 60dfc690
```

### Delete a single session

```bash
cs delete <session-id>
```

You will be prompted for confirmation before deletion.

### Bulk delete sessions by number

Delete multiple sessions by specifying their numbers directly:

```bash
cs select 1,3,5    # Delete sessions 1, 3, and 5
cs select 1-5      # Delete sessions 1 through 5
cs select all      # Delete all sessions
```

Use `cs list` first to see session numbers.

### Clean up orphaned history entries

```bash
cs cleanup
```

This removes entries from `~/.claude/history.jsonl` that no longer have corresponding session files. Useful if you manually deleted session files or if the history got out of sync.

## VSCode Plugin Refresh

When you delete sessions using this tool:

1. **History entries** are removed from `~/.claude/history.jsonl`
2. **Session files** are deleted from `~/.claude/projects/`

The VSCode Claude plugin should automatically detect these changes and refresh its session list. If the session list doesn't update:

- Run `cs cleanup` to ensure history.jsonl is in sync(normally not necessary)
- Reload the VSCode window (Ctrl+Shift+P → "Developer: Reload Window")

## Session Storage

Claude Code stores sessions in `~/.claude/projects/` as `.jsonl` files:

```
~/.claude/
├── history.jsonl                    # Index of sessions
└── projects/
    └── <project-path-encoded>/
        ├── <session-uuid>.jsonl     # Session file
        └── <session-uuid>/          # Subagent directory (if any)
            └── subagents/
```

When you delete a session, all related files are removed.

## Commands

| Command | Description |
|---------|-------------|
| `list` | List all sessions with numbers |
| `search <keyword>` | Search sessions by keyword |
| `info <id>` | Show detailed session info |
| `delete <id>` | Delete a single session |
| `select <sessions>` | Bulk delete sessions by number |
| `cleanup` | Remove orphaned history entries |
