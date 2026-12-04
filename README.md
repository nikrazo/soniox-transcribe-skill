# Soniox transcribe: a Claude Code skill

Transcribe `.mp4` and `.m4a` recordings to Markdown with the
[Soniox](https://soniox.com) async speech-to-text API.

- Speaker separation: Claude infers names from the participants you mention,
  or asks you to name each speaker
- Names, jargon and a description sent as context to improve accuracy
- Uploads and transcriptions deleted from Soniox after each run by default

## Requirements

- [Claude Code](https://claude.com/claude-code)
- [uv](https://docs.astral.sh/uv/)
- A Soniox API key from the [Soniox Console](https://console.soniox.com).
  Usage is billed by Soniox.

## Install

From a clone of this repository:

    mkdir -p ~/.claude/skills ~/.config/soniox
    cp -R skills/transcribe ~/.claude/skills/
    touch ~/.config/soniox/.env
    chmod 600 ~/.config/soniox/.env

If you already have a skill named `transcribe`, back it up first.

Add this line to `~/.config/soniox/.env` in a text editor:

    SONIOX_API_KEY=your_key_here

A `SONIOX_API_KEY` environment variable takes priority over the file.

## Use with Claude Code

Start a new session, then:

    /transcribe /path/to/recording.m4a - a meeting between <names> about <topic>

Claude saves meeting transcripts in a `Meetings` folder inside the directory
where the session is running, creating it once the transcript exists. Other
transcripts are saved in the session directory. You can choose another place.
The recording stays where it is. If you say who was on the call, it infers which
speaker is who and asks only when unsure. If not, it shows sample quotes for
each speaker and asks you to name them.

## Use from the terminal

    S=~/.claude/skills/transcribe/scripts/transcribe.py
    uv run $S recording.m4a              # writes recording.md
    uv run $S recording.m4a -s           # label speakers
    uv run $S recording.m4a -l en        # language hint
    uv run $S recording.m4a -t "<name>" -d "<what it is about>"
    uv run $S recording.m4a -c glossary.md
    uv run $S --help                     # all options

In a context file, bullet lines are terms, other lines are background, and
headings and front matter are ignored.

## Privacy and limits

- Your audio and context are sent to Soniox. Get consent from the people
  recorded where required.
- Remote data is deleted after each run unless you pass `--keep`. An
  interrupted run or failed deletion can leave data on Soniox.
- Limits: 300 minutes per file, about 10,000 characters of context.

## Tests

    uv run --with pytest --with requests pytest

## License

[MIT](LICENSE)
