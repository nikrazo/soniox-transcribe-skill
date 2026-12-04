---
name: transcribe
description: Transcribe an .mp4 or .m4a recording to a Markdown file using the local Soniox tool. Use when the user asks to transcribe an audio or video file, or types /transcribe with a file path.
---

# Transcribe a recording

Tool: `~/.claude/skills/transcribe/scripts/transcribe.py` (API key is read from `~/.config/soniox/.env`; never print that file).

## Run

    uv run ~/.claude/skills/transcribe/scripts/transcribe.py "/path/to/file.m4a" -s

- Paths pasted from a terminal may contain backslash escapes (`\ `, `\~`). Remove them and quote the path.
- Output is `<input name>.md` next to the input. Change it with `-o`.
- `-s` labels speakers; use it for meetings and calls. Omit it for a single-voice memo.
- `-l en` (repeatable) gives language hints. `--json` also saves token timestamps. `--keep` leaves the data on Soniox.
- If the output exists, ask before using `-f`; it may be a hand-written note.
- Set a Bash timeout of 600000 ms, or run in the background for long recordings.

## Context (improves names and jargon)

- `-t "<name>"` (repeatable): exact spelling of a name or unusual word.
- `-d "..."`: short description of the recording.
- `-c /path/glossary.md` (repeatable): reusable file; bullets are terms, other lines are background.

Build these from what the user says about the recording: put people, companies and acronyms in `-t`, and the topic in `-d`. Do not invent names or spellings; ask if unsure. Limit is about 10,000 characters.

## Workflow for meetings

Example request: "<file> - transcribe this meeting between <person A>, <person B> and <person C>. We talked about <topic>."

1. Transcribe with `-s`, passing each person and company as `-t` and the topic and participants as `-d`.
2. After the `.md` file is saved, read it and ask the user in chat to name the speakers. Then stop and wait for the answer. List every speaker label found in the file, each with its turn count and two or three short distinctive quotes with timestamps, so the user can recognize the voice:

       Saved: <path>
       Please name the speakers (participants you mentioned: <names>):
       - Speaker 1 (42 turns): "..." (00:01:10), "..." (00:05:32)
       - Speaker 2 (37 turns): "..." (00:00:04), "..." (00:12:01)
       - Speaker 3 (5 turns): "..." (00:20:15), "..." (00:21:40)
       Reply like "1 = <name>, 2 = <name>, 3 = <name>". You can skip any.

   You may add a "likely <name>" guess when the transcript gives clear evidence; mark it as a guess.
   The number of labels may differ from the number of participants; say so if it does.
3. When the user answers, edit the same `.md` file: replace each `**Speaker N**` label with `**Name**`. Change labels only, never the spoken text. Skipped speakers keep their number. Two labels may get the same name.
4. Confirm which labels changed and which remain.

If the file has no speaker labels (only one voice detected), say so and skip the question.

## Rules

- Never write anything about a real recording (names, companies, topics, quotes, file paths) into this skill folder. Pass context on the command line for that run only. Keep context files outside it.
- Each run uploads the audio to Soniox and may cost credit. Transcribe only the files the user asked for.
- Only `.mp4` and `.m4a` are accepted; the limit is 300 minutes per file.
- Report the saved path. Pass on any deletion warnings, since data may remain on Soniox.
- Speaker numbers are not names. Never rename them without the user's answer.
