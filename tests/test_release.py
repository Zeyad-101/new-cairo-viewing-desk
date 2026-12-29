from pathlib import Path
import tomllib


def test_release_version_matches_api_and_lockfile():
    from desk.api import app

    project = tomllib.loads(Path("pyproject.toml").read_text("utf8"))["project"]
    packages = tomllib.loads(Path("uv.lock").read_text("utf8"))["package"]
    locked = next(p["version"] for p in packages if p["name"] == project["name"])
    assert app.version == locked == project["version"] == "1.0.0"
    assert app.title == "Midan"


def test_public_demo():
    for path in ("README.md", "docs/demo.md", "docs/media/desk.png",
                 "docs/media/viewing.mp4", "docs/media/Midan-Case-Study.pdf",
                 "docs/releases/v1.0.0.md", "reports/evaluation.md"):
        assert Path(path).stat().st_size > 0
    assert "EXTRACT_MODE" in Path("README.md").read_text(encoding="utf-8")


def test_reset_only_removes_seeded_conversations(db, slot_ids, monkeypatch):
    from desk.sessions import Session
    from desk.visits import approve, reserve
    from desk.web import load_examples
    from desk.store import Event, accept

    monkeypatch.setenv("EXTRACT_MODE", "replay")
    session = Session(role="consultant", subject="Dina", csrf="test")
    accept(Event(event_id="other", conversation_id="other", text="stop"))
    load_examples(session)
    offer = approve("NC-104", 2, "A", slot_ids[:1], "Dina")
    reserve("choice", "NC-104", offer["offer_id"], slot_ids[0])
    sql = Path("scripts/reset_examples.sql").read_text("utf8")
    db.execute(sql)
    db.execute(sql)
    assert db.execute("SELECT id FROM conversations").fetchall() == [("other",)]
    assert not db.execute("SELECT id FROM bookings").fetchall()
    load_examples(session)
    assert db.execute("SELECT count(*) FROM conversations").fetchone() == (5,)
