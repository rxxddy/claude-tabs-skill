# Claude Tabs Skill

A Claude Code skill that lets any chat work with your other chats in Windows Terminal: see what is open, open old chats or start new ones, type messages and slash commands into them, and bring back the answers.

## Examples

Say it in any Claude Code chat:

- "Which chats are open?"
- "Open the chat about the website"
- "Ask the backend chat where it stopped and bring me the answer"
- "Type /rc in the website chat"
- "Start three new Claudes, give each one a task and collect the results"

## Requirements

- Windows 10 or 11 with Windows Terminal
- Claude Code (`claude` in PATH)
- Python 3.8 or newer, no extra packages

## Install

```powershell
powershell -ExecutionPolicy Bypass -File install.ps1
```

Or copy the `claude-tabs` folder to `~/.claude/skills`. If an open chat does not see the skill, restart that chat.

## How it works

`scripts/tabs.py` finds running chats through the session files in `~/.claude/sessions`, attaches to the console of the chosen tab and types there, as the keyboard would. This is why slash commands and menus work. Answers are read from the chat transcript.

## Safety

The script does not type over an unfinished draft or an open menu unless it is run with `--force`. It also refuses to type into the chat it is run from.

The skill instructions tell Claude to:

- send only what you asked for;
- show you permission questions from other chats and never approve them on its own;
- use `/rc`, `/clear` and `/exit` only when you ask for them;
- stop and report after about 5 exchanges between chats.

These are instructions to the model, not technical limits. Text typed by the skill counts as your own words in the other chat, so review what it sends.

## Good to know

- Every open chat uses memory and your plan's limits.
- After `/exit` the tab stays open with PowerShell.
- The session and transcript files are internal to Claude Code and may change in a future version.
