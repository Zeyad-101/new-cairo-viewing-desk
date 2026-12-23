"""Provision only the local Midan Compose project and its private n8n volume."""
import argparse
import json
import os
import re
import secrets
import subprocess
import sys
import time
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parents[1]
IDS = {"intake": "MidanIntake00001", "drain": "MidanDrain000001", "reminders": "MidanRemind00001"}


def configure(path):
    lines = path.read_text(encoding="utf-8-sig").splitlines() if path.exists() else []
    values = {}
    for line in lines:
        if "=" in line and not line.lstrip().startswith("#"):
            key, value = line.split("=", 1)
            if key in values:
                raise ValueError(f"Duplicate setting: {key}")
            values[key] = value
    defaults = {"API_PORT": "18080", "DB_PORT": "55432", "N8N_PORT": "15678", "EXTRACT_MODE": "replay"}
    for key in ("POSTGRES_PASSWORD", "INTERNAL_TOKEN", "SESSION_SECRET", "WEBHOOK_TOKEN", "N8N_ENCRYPTION_KEY"):
        if not values.get(key):
            defaults[key] = secrets.token_hex(32)
    for name, database in [("DATABASE_URL", "desk"), ("TEST_DATABASE_URL", "desk_test")]:
        defaults[name] = "postgresql://desk:${POSTGRES_PASSWORD}@127.0.0.1:${DB_PORT}/" + database
    for key, value in defaults.items():
        if not values.get(key):
            if key in values:
                lines[lines.index(key + "=")] = key + "=" + value
            else:
                lines.append(key + "=" + value)
            values[key] = value
    for port in ("API_PORT", "DB_PORT", "N8N_PORT"):
        if not 0 < int(values[port]) < 65536:
            raise ValueError(f"Invalid {port}")
    output = "\n".join(lines) + "\n"
    if not path.exists() or path.read_text(encoding="utf-8") != output:
        with path.open("w", encoding="utf-8", newline="\n") as f:
            f.write(output)
    return values


def exports():
    result = []
    for stem, expected in IDS.items():
        item = json.loads((ROOT / "workflows" / f"{stem}.json").read_text(encoding="utf-8"))
        if item.get("id") != expected:
            raise ValueError(f"Unexpected workflow ID in {stem}")
        result.append(item)
    return result


def credentials(values):
    return [{"id": cid, "name": label, "type": "httpHeaderAuth",
             "data": {"name": header, "value": values[key]}}
            for cid, label, header, key in (
                ("MidanWebhook0001", "Midan webhook", "X-Webhook-Token", "WEBHOOK_TOKEN"),
                ("MidanApi00000001", "Midan API", "X-Internal-Token", "INTERNAL_TOKEN"))]


def verify_ids(found, expected, published=False):
    for item in expected:
        matches = [row for row in found if row["id"] == item["id"] or row["name"] == item["name"]]
        if not matches and not published:
            continue
        if len(matches) != 1 or matches[0]["id"] != item["id"] or matches[0]["name"] != item["name"]:
            raise ValueError(f"Missing, duplicated or mismatched n8n resource: {item['name']}")
        if published and "nodes" in item and not (matches[0]["active"] and matches[0]["activeVersionId"]):
            raise ValueError(f"Workflow not published: {item['name']}")


def bootstrap(path, project):
    flows = exports()
    config = configure(path)
    command = ["docker", "compose", "--env-file", str(path), "-p", project]
    env = {k: v for k, v in os.environ.items() if k not in config and not k.startswith("COMPOSE_")}

    def run(*args, data=None):
        result = subprocess.run([*command, *args], cwd=ROOT, env=env, input=data,
                                encoding="utf-8", errors="replace", capture_output=True, timeout=480)
        if result.returncode:
            message = result.stdout + result.stderr
            for key, value in config.items():
                if value and ("TOKEN" in key or "KEY" in key or "PASSWORD" in key or "SECRET" in key):
                    message = message.replace(value, "[redacted]")
            raise SystemExit(message[-1800:])
        return result.stdout.strip()

    def verify(published=False):
        # Only read identity and publication metadata from the pinned SQLite schema.
        check = """
        const db=new (require('node:sqlite').DatabaseSync)('/home/node/.n8n/database.sqlite',{readOnly:true});
        console.log(JSON.stringify([
            db.prepare('SELECT id,name,active,activeVersionId FROM workflow_entity').all(),
            db.prepare('SELECT id,name FROM credentials_entity').all()
        ]));
        """
        workflows, auth = json.loads(run("exec", "-T", "n8n", "node", "-e", check))
        verify_ids(workflows, flows, published)
        verify_ids(auth, credentials(config), published)

    print("Starting PostgreSQL", flush=True)
    run("up", "-d", "--wait", "db")

    def sql(statement):
        return run("exec", "-T", "db", "psql", "-XAtq", "-v", "ON_ERROR_STOP=1",
                   "-U", "desk", "-d", "desk", data=statement)

    if not sql("SELECT 1 FROM pg_database WHERE datname='desk_test'"):
        sql("CREATE DATABASE desk_test;")
    for migration, marker in (("001", "conversations"), ("002", "bookings")):
        if not sql(f"SELECT to_regclass('public.{marker}')"):
            sql("BEGIN;\n" + (ROOT / "db" / f"{migration}.sql").read_text() + "\nCOMMIT;")
    sql((ROOT / "db" / "003.sql").read_text())
    sql((ROOT / "db" / "004.sql").read_text())
    sql("SELECT seed_viewing_slots();")
    print("Building the local API", flush=True)
    run("up", "-d", "--build", "--wait", "api")
    # n8n creates the active credential encryption key on first server startup.
    run("up", "-d", "--wait", "n8n")
    verify()
    run("stop", "n8n")
    print("Importing credentials and publishing workflows", flush=True)
    # Pass credentials through stdin. Temporary files disappear with the one-off container.
    setup = """
        set -eu
        umask 077
        node -e 'const fs=require("node:fs"), data=JSON.parse(fs.readFileSync(0,"utf8"));
          for(const key of ["auth","flows"])fs.writeFileSync("/tmp/"+key+".json",JSON.stringify(data[key]))'
        n8n import:credentials --input=/tmp/auth.json
        n8n import:workflow --input=/tmp/flows.json
        for id in MidanIntake00001 MidanDrain000001 MidanRemind00001; do
            n8n publish:workflow --id="$id"
        done
    """
    run("run", "--no-deps", "--rm", "-T", "--entrypoint", "sh", "n8n", "-ec", setup,
        data=json.dumps({"auth": credentials(config), "flows": flows}))
    run("up", "-d", "--wait", "n8n")
    verify(published=True)
    url = f"http://127.0.0.1:{config['N8N_PORT']}/webhook/inquiry"
    with httpx.Client(trust_env=False, timeout=8) as client:
        for _ in range(20):
            probe = {"event_id": "probe", "conversation_id": "probe", "text": " "}
            response = client.post(url, json=probe, headers={"X-Webhook-Token": config["WEBHOOK_TOKEN"]})
            if response.status_code == 422 and any(
                isinstance(error, dict) and error.get("loc") == ["body", "text"]
                for error in response.json().get("detail", [])
            ):
                break
            time.sleep(1)
        else:
            raise SystemExit(f"Webhook validation probe returned {response.status_code}")
    print(f"Ready: http://127.0.0.1:{config['API_PORT']}/")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--env-file", type=Path, default=ROOT / ".env")
    parser.add_argument("--project", default="new-cairo-desk")
    args = parser.parse_args()
    if not re.fullmatch(r"new-cairo-desk|deskflow-[0-9a-f]+", args.project):
        sys.exit("Expected the Midan project or an isolated test project")
    bootstrap(args.env_file.resolve(), args.project)
