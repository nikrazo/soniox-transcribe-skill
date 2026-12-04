---
name: transcribe
description: Transcribe an .mp4 or .m4a recording to a Markdown file using the local Soniox tool. Use when the user asks to transcribe an audio or video file, or types /transcribe with a file path.
---

# Transcribe a recording

Tool: `~/.claude/skills/transcribe/scripts/transcribe.py` (API key is read from `~/.config/soniox/.env`; never print that file).

## Run

    uv run ~/.claude/skills/transcribe/scripts/transcribe.py "/path/to/file.m4a" -s -o "<session directory>/<input name>.md"

- Paths pasted from a terminal may contain backslash escapes (`\ `, `\~`). Remove them and quote the path.
- Save output in the directory where the Claude session is running, unless the user states otherwise. Meeting transcripts go in its `Meetings` folder (see the meeting workflow). Always pass `-o` with an absolute path; without it the tool writes next to the input.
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
   Meeting transcripts are stored in `<session directory>/Meetings/`, unless the user states otherwise. Create the folder only once the transcription file exists: first check that `Meetings/<input name>.md` is not already there (if it is, ask before replacing it), transcribe with `-o` pointing at the session directory, and after the run succeeds, `mkdir -p` the `Meetings` folder and move the new `.md` (and `.json`, if any) into it with `mv -n`. If the session directory already holds a file with that name, ask first. The recording is not moved.
2. After the `.md` file is in `Meetings`, read all of it. What happens next depends on whether the user said who was on the call.

### The user said who was on the call

Infer which label is which person from what the user told you (roles, who asked questions, who presented, topics) and from the transcript (introductions, names used to address someone, what each speaker says about themselves).

- When the evidence is clear, edit the labels without asking first. Then report each mapping with its turn count and the evidence (a short quote with timestamp), say that it is inferred, and invite corrections.
- Label only the speakers you can tell apart with confidence. For the rest, keep the number and ask the user, using the list format below.
- If the number of labels differs from the number of participants, say so. Never force a name onto an extra label.

### The user gave no speakers

List every speaker label found in the file, each with its turn count and two or three short distinctive quotes with timestamps, so the user can recognize the voice. Ask the user to name them, then stop and wait for the answer.

    Saved: <path>
    Please name the speakers:
    - Speaker 1 (42 turns): "..." (00:01:10), "..." (00:05:32)
    - Speaker 2 (37 turns): "..." (00:00:04), "..." (00:12:01)
    - Speaker 3 (5 turns): "..." (00:20:15), "..." (00:21:40)
    Reply like "1 = <name>, 2 = <name>, 3 = <name>". You can skip any.

### Editing labels

3. Edit the same `.md` file: replace each `**Speaker N**` label with `**Name**`. Change labels only, never the spoken text. Skipped speakers keep their number. Two labels may get the same name.
4. Confirm which labels changed and which remain.

If the file has no speaker labels (only one voice detected), say so and skip the question.

## Rules

- Never write anything about a real recording (names, companies, topics, quotes, file paths) into this skill folder. Pass context on the command line for that run only. Keep context files outside it.
- Each run uploads the audio to Soniox and may cost credit. Transcribe only the files the user asked for.
- Only `.mp4` and `.m4a` are accepted; the limit is 300 minutes per file.
- Leave the recording where it is. Never copy, move or delete it unless the user asks.
- Report the saved path. Pass on any deletion warnings, since data may remain on Soniox.
- Speaker numbers are not names. Rename them only from the user's answer or from clear evidence matched to participants the user named. Never invent a name.
