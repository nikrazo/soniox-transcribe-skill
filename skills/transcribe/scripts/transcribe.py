#!/usr/bin/env python3
# /// script
# requires-python = ">=3.9"
# dependencies = ["requests>=2.31"]
# ///
"""Transcribe an .mp4 or .m4a file with the Soniox async speech-to-text API."""

import argparse
import json
import os
import sys
import time
from pathlib import Path

import requests

API_BASE = "https://api.soniox.com/v1"
DEFAULT_MODEL = "stt-async-v6"
MAX_CONTEXT_CHARS = 10000
KEY_FILE = Path("~/.config/soniox/.env")


class TranscribeError(Exception):
    pass


def load_api_key():
    """Read SONIOX_API_KEY from the environment, else from KEY_FILE."""
    key = os.environ.get("SONIOX_API_KEY", "").strip()
    env_file = KEY_FILE.expanduser()
    if not key and env_file.is_file():
        for line in env_file.read_text().splitlines():
            name, sep, value = line.partition("=")
            if sep and name.strip() == "SONIOX_API_KEY":
                key = value.strip().strip("\"'")
    if not key:
        raise TranscribeError(f"SONIOX_API_KEY is not set (export it, or put it in {KEY_FILE}).")
    return key


def parse_context_file(content):
    """Split a Markdown context file into (terms, background text).

    Bullet lines are terms; other lines are background. Headings and YAML
    front matter are ignored.
    """
    lines = content.lstrip("\ufeff").splitlines()
    if lines and lines[0].strip() == "---":
        for index in range(1, len(lines)):
            if lines[index].strip() == "---":
                lines = lines[index + 1:]
                break
    terms, text = [], []
    for line in (line.strip() for line in lines):
        if line.startswith(("- ", "* ")):
            terms.append(line[2:].strip())
        elif line and not line.startswith("#"):
            text.append(line)
    return terms, " ".join(text)


def build_context(context_files, terms, description):
    """Merge context files and command-line values into a Soniox context object."""
    all_terms, texts = [], []
    for path in context_files:
        file_terms, file_text = parse_context_file(path.read_text(encoding="utf-8"))
        all_terms += file_terms
        texts.append(file_text)
    all_terms += terms
    texts.append(description or "")
    context = {}
    unique = list(dict.fromkeys(term.strip() for term in all_terms if term.strip()))
    if unique:
        context["terms"] = unique
    text = "\n".join(part.strip() for part in texts if part.strip())
    if text:
        context["text"] = text
    size = len(json.dumps(context, ensure_ascii=False))
    if context and size > MAX_CONTEXT_CHARS:
        raise TranscribeError(f"Context is too long ({size} characters, limit {MAX_CONTEXT_CHARS}).")
    return context


def call(session, method, path, **kwargs):
    kwargs.setdefault("timeout", 60)
    response = session.request(method, API_BASE + path, **kwargs)
    if not response.ok:
        try:
            detail = response.json().get("message") or response.text
        except ValueError:
            detail = response.text
        raise TranscribeError(f"{method} {path} failed ({response.status_code}): {detail}")
    return response.json() if response.content else None


def wait_until_done(session, transcription_id, poll_seconds, max_wait):
    deadline = time.monotonic() + max_wait
    failures = 0
    while True:
        try:
            info = call(session, "GET", f"/transcriptions/{transcription_id}")
            failures = 0
        except (requests.ConnectionError, requests.Timeout):
            failures += 1
            if failures >= 5:
                raise
        else:
            if info["status"] == "completed":
                return
            if info["status"] == "error":
                raise TranscribeError(f"Transcription failed: {info.get('error_message')}")
        if time.monotonic() >= deadline:
            raise TranscribeError(f"Gave up after {max_wait}s waiting for the transcription.")
        time.sleep(poll_seconds)


def cleanup(session, transcription_id, file_id):
    """Delete the remote transcription, then the uploaded file. Never raises."""
    targets = []
    if transcription_id:
        targets.append(f"/transcriptions/{transcription_id}")
    if file_id:
        targets.append(f"/files/{file_id}")
    for path in targets:
        try:
            call(session, "DELETE", path)
        except (TranscribeError, requests.RequestException) as error:
            print(f"Warning: could not delete {path} from Soniox: {error}", file=sys.stderr)
            # Deleting the file under an unfinished transcription would make it fail.
            return


def transcribe(session, audio_path, options, poll_seconds=3, max_wait=3600, keep=False):
    file_id = transcription_id = None
    try:
        log(f"Uploading {audio_path.name}...")
        with audio_path.open("rb") as handle:
            file_id = call(session, "POST", "/files",
                           files={"file": (audio_path.name, handle)}, timeout=600)["id"]
        transcription_id = call(session, "POST", "/transcriptions",
                                json={**options, "file_id": file_id})["id"]
        log("Transcribing...")
        wait_until_done(session, transcription_id, poll_seconds, max_wait)
        return call(session, "GET", f"/transcriptions/{transcription_id}/transcript")
    finally:
        if not keep:
            cleanup(session, transcription_id, file_id)


def format_transcript(transcript):
    """Markdown body: plain text, or one paragraph per speaker turn."""
    tokens = transcript.get("tokens") or []
    if not any(token.get("speaker") for token in tokens):
        return transcript["text"].strip() + "\n"
    turns = []
    for token in tokens:
        speaker = token.get("speaker")
        if not turns or turns[-1][0] != speaker:
            turns.append([speaker, token["start_ms"], ""])
        turns[-1][2] += token["text"]
    return "\n\n".join(
        f"**Speaker {speaker}** ({timestamp(start)}): {text.strip()}"
        for speaker, start, text in turns
    ) + "\n"


def timestamp(ms):
    minutes, seconds = divmod(ms // 1000, 60)
    hours, minutes = divmod(minutes, 60)
    return f"{hours:02}:{minutes:02}:{seconds:02}"


def log(message):
    print(message, file=sys.stderr)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("audio", type=Path, help="path to the .mp4 or .m4a file")
    parser.add_argument("-o", "--output", type=Path, help="output .md (default: next to input)")
    parser.add_argument("-l", "--language", action="append",
                        help="language hint such as en; repeat for several")
    parser.add_argument("-s", "--speakers", action="store_true", help="label speakers")
    parser.add_argument("-t", "--term", action="append", default=[],
                        help="name or word to spell exactly like this; repeat for several")
    parser.add_argument("-d", "--description", help="what the recording is about")
    parser.add_argument("-c", "--context-file", action="append", default=[], type=Path,
                        help="Markdown file: bullets are terms, other lines are background")
    parser.add_argument("--json", action="store_true",
                        help="also save the raw response with per-token timestamps")
    parser.add_argument("--model", default=DEFAULT_MODEL, help="default: %(default)s")
    parser.add_argument("--keep", action="store_true",
                        help="leave the file and transcription on Soniox")
    parser.add_argument("-f", "--force", action="store_true", help="overwrite existing output")
    args = parser.parse_args(argv)

    try:
        if not args.audio.is_file():
            raise TranscribeError(f"File not found: {args.audio}")
        if args.audio.suffix.lower() not in (".mp4", ".m4a"):
            raise TranscribeError("Input must be an .mp4 or .m4a file.")
        output = args.output or args.audio.with_suffix(".md")
        outputs = [output] + ([output.with_suffix(".json")] if args.json else [])
        if len(set(outputs)) != len(outputs):
            raise TranscribeError("With --json, the --output name cannot end in .json.")
        for path in outputs:
            if path.resolve() == args.audio.resolve():
                raise TranscribeError("Output would overwrite the input file.")
            if path.exists() and not args.force:
                raise TranscribeError(f"{path} already exists (use --force to overwrite).")
            if not path.parent.is_dir():
                raise TranscribeError(f"Output folder does not exist: {path.parent}")

        options = {"model": args.model, "enable_speaker_diarization": args.speakers}
        if args.language:
            options["language_hints"] = args.language
        context = build_context(args.context_file, args.term, args.description)
        if context:
            options["context"] = context
            log(f"Sending context: {len(context.get('terms', []))} terms"
                f"{' and a description' if 'text' in context else ''}.")

        session = requests.Session()
        session.headers["Authorization"] = f"Bearer {load_api_key()}"
        transcript = transcribe(session, args.audio, options, keep=args.keep)

        output.write_text(f"# {args.audio.stem}\n\n{format_transcript(transcript)}",
                          encoding="utf-8")
        if args.json:
            output.with_suffix(".json").write_text(
                json.dumps(transcript, ensure_ascii=False, indent=2), encoding="utf-8")
        log(f"Saved {', '.join(str(path) for path in outputs)}")
        return 0
    except (TranscribeError, requests.RequestException, OSError, UnicodeError) as error:
        log(f"Error: {error}")
        return 1
    except KeyboardInterrupt:
        log("Interrupted.")
        return 130


if __name__ == "__main__":
    sys.exit(main())
