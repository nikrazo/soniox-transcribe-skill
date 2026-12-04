import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "skills" / "transcribe" / "scripts"))
import transcribe as t


class Response:
    def __init__(self, status, body=None):
        self.ok = status < 400
        self.status_code = status
        self._body = body
        self.content = b"" if body is None else json.dumps(body).encode()
        self.text = self.content.decode()

    def json(self):
        return self._body


class FakeSession:
    def __init__(self, final_status="completed"):
        self.headers = {}
        self.calls = []
        self.payload = None
        self.statuses = ["processing", final_status]

    def request(self, method, url, **kwargs):
        path = url[len(t.API_BASE):]
        self.calls.append((method, path))
        if method == "DELETE":
            return Response(204)
        if path == "/files":
            return Response(201, {"id": "f1"})
        if path == "/transcriptions":
            assert kwargs["json"]["file_id"] == "f1"
            self.payload = kwargs["json"]
            return Response(201, {"id": "t1"})
        if path.endswith("/transcript"):
            return Response(200, {"text": "Hi there. Hello.", "tokens": [
                {"text": "Hi", "start_ms": 0, "speaker": "1"},
                {"text": " there.", "start_ms": 300, "speaker": "1"},
                {"text": " Hello.", "start_ms": 61000, "speaker": "2"}]})
        return Response(200, {"status": self.statuses.pop(0), "error_message": "bad audio"})


def run(tmp_path, monkeypatch, session, *extra):
    audio = tmp_path / "a.mp4"
    audio.write_bytes(b"x")
    monkeypatch.setenv("SONIOX_API_KEY", "test")
    monkeypatch.setattr(t.requests, "Session", lambda: session)
    monkeypatch.setattr(t.time, "sleep", lambda s: None)
    return t.main([str(audio), *extra])


def test_success_writes_speakers_and_cleans_up(tmp_path, monkeypatch):
    session = FakeSession()
    assert run(tmp_path, monkeypatch, session, "-s", "--json") == 0
    assert (tmp_path / "a.md").read_text() == (
        "# a\n\n**Speaker 1** (00:00:00): Hi there.\n\n**Speaker 2** (00:01:01): Hello.\n")
    assert (tmp_path / "a.json").is_file()
    assert session.calls[-2:] == [("DELETE", "/transcriptions/t1"), ("DELETE", "/files/f1")]


def test_failure_still_cleans_up(tmp_path, monkeypatch):
    session = FakeSession("error")
    assert run(tmp_path, monkeypatch, session) == 1
    assert not (tmp_path / "a.md").exists()
    assert session.calls[-1] == ("DELETE", "/files/f1")


def test_existing_output_is_not_overwritten(tmp_path, monkeypatch):
    (tmp_path / "a.md").write_text("mine")
    session = FakeSession()
    assert run(tmp_path, monkeypatch, session) == 1
    assert session.calls == []
    assert (tmp_path / "a.md").read_text() == "mine"


def test_context_is_merged_and_sent(tmp_path, monkeypatch):
    glossary = tmp_path / "glossary.md"
    glossary.write_text("---\ntags: x\n---\n# Heading\nSome background.\n\n- Zoë\n- Acme\n",
                        encoding="utf-8")
    session = FakeSession()
    assert run(tmp_path, monkeypatch, session, "-c", str(glossary),
               "-t", "Alex", "-t", "Acme", "-d", "Sample call.") == 0
    assert session.payload["context"] == {
        "terms": ["Zoë", "Acme", "Alex"],
        "text": "Some background.\nSample call."}


def test_no_context_by_default(tmp_path, monkeypatch):
    session = FakeSession()
    assert run(tmp_path, monkeypatch, session) == 0
    assert "context" not in session.payload


def test_oversized_context_stops_before_upload(tmp_path, monkeypatch):
    session = FakeSession()
    assert run(tmp_path, monkeypatch, session, "-d", "x" * 10001) == 1
    assert session.calls == []


def test_key_is_read_from_config_file(tmp_path, monkeypatch):
    key_file = tmp_path / ".env"
    key_file.write_text("SONIOX_API_KEY='from-file'\n")
    monkeypatch.setattr(t, "KEY_FILE", key_file)
    monkeypatch.delenv("SONIOX_API_KEY", raising=False)
    assert t.load_api_key() == "from-file"
    monkeypatch.setenv("SONIOX_API_KEY", "from-env")
    assert t.load_api_key() == "from-env"
