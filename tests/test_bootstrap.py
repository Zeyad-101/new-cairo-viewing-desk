import runpy
from pathlib import Path

import pytest

ROOT = Path(__file__).parents[1]
setup = runpy.run_path(str(ROOT / "scripts/bootstrap.py"))


@pytest.mark.parametrize("example", [True, False])
def test_repeated_configuration_preserves_secrets_and_ports(tmp_path, example):
    path = tmp_path / ".env"
    if example:
        path.write_bytes((ROOT / ".env.example").read_bytes())
    else:
        path.write_text("DB_PORT=55433\nAPI_PORT=18081\n")
    config = setup["configure"](path)
    original = path.read_bytes()
    assert setup["configure"](path) == config
    assert path.read_bytes() == original
    assert config["DB_PORT"] == ("55432" if example else "55433")
    assert original.index(b"POSTGRES_PASSWORD=") < original.index(b"DATABASE_URL=")
    assert len({config[key] for key in ("WEBHOOK_TOKEN", "N8N_ENCRYPTION_KEY", "INTERNAL_TOKEN")}) == 3


def test_publication_guard():
    verify = setup["verify_ids"]
    expected = setup["exports"]()
    live = [flow | {"active": True, "activeVersionId": "v1"} for flow in expected]
    verify(live, expected, True)
    for bad in (live + live, live[1:], [live[0] | {"id": "changed"}, *live[1:]],
                [live[0] | {"active": False}, *live[1:]]):
        with pytest.raises(ValueError):
            verify(bad, expected, True)
