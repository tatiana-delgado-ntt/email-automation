"""Deteta emails na caixa Outlook via Microsoft Graph (permissão Application Mail.Read).

Requer sessão Azure já iniciada (azure/login no GitHub Actions, ou `az login` localmente).
Grava cada email em output/emails-detetados/<id>.json no formato dos emails de teste.
"""
import json
import os
import re
import subprocess
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import requests

GRAPH = "https://graph.microsoft.com/v1.0"
OUT_DIR = Path("output") / "emails-detetados"
STATE_RETENTION_DAYS = 7


def get_token() -> str:
    result = subprocess.run(
        ["az", "account", "get-access-token",
         "--resource", "https://graph.microsoft.com",
         "--query", "accessToken", "-o", "tsv"],
        capture_output=True, text=True, shell=(os.name == "nt"),
    )
    if result.returncode != 0:
        sys.exit(f"Falha ao obter token: {result.stderr.strip()}")
    return result.stdout.strip()


def fetch_messages(token: str, mailbox: str, since: datetime) -> list[dict]:
    url = f"{GRAPH}/users/{mailbox}/mailFolders/inbox/messages"
    params = {
        "$filter": f"receivedDateTime ge {since.strftime('%Y-%m-%dT%H:%M:%SZ')}",
        "$select": "id,internetMessageId,subject,from,receivedDateTime,hasAttachments,body",
        "$orderby": "receivedDateTime desc",
        "$top": "50",
    }
    headers = {"Authorization": "Bearer " + token, "Prefer": 'outlook.body-content-type="text"'}
    messages = []
    while url:
        resp = requests.get(url, headers=headers, params=params, timeout=30)
        if resp.status_code in (401, 403):
            sys.exit(
                f"Acesso negado ({resp.status_code}) à caixa {mailbox}. "
                "Verificar admin consent de Mail.Read e a Application Access Policy.\n"
                f"{resp.text}"
            )
        resp.raise_for_status()
        data = resp.json()
        messages.extend(data.get("value", []))
        url, params = data.get("@odata.nextLink"), None
    return messages


def load_state(path: Path, cutoff: datetime) -> dict[str, str]:
    """internetMessageId -> receivedDateTime; descarta entradas mais antigas que o cutoff."""
    if not path.exists():
        return {}
    state = json.loads(path.read_text(encoding="utf-8") or "{}")
    return {k: v for k, v in state.items() if parse_dt(v) >= cutoff}


def parse_dt(value: str) -> datetime:
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


def main() -> None:
    mailbox = os.environ.get("MAILBOX_ADDRESS")
    if not mailbox:
        sys.exit("MAILBOX_ADDRESS não definido.")
    minutes = int(os.environ.get("LOOKBACK_MINUTES") or 30)
    now = datetime.now(timezone.utc)
    since = now - timedelta(minutes=minutes)
    state_path = Path(os.environ.get("STATE_FILE") or "state/processed.json")
    state = load_state(state_path, now - timedelta(days=STATE_RETENTION_DAYS))

    fetched = fetch_messages(get_token(), mailbox, since)
    messages = [m for m in fetched if (m.get("internetMessageId") or m["id"]) not in state]
    print(
        f"{len(fetched)} email(s) nos últimos {minutes} min em {mailbox}; "
        f"{len(messages)} novo(s)"
    )

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    for msg in messages:
        sender = (msg.get("from") or {}).get("emailAddress", {}).get("address", "")
        print(f"- {msg['receivedDateTime']} | {sender} | {msg.get('subject')}")
        email = {
            "subject": msg.get("subject", ""),
            "from": sender,
            "receivedDateTime": msg["receivedDateTime"],
            "hasAttachments": msg.get("hasAttachments", False),
            "body": {
                "contentType": msg["body"]["contentType"],
                "content": msg["body"]["content"],
            },
        }
        name = re.sub(r"[^A-Za-z0-9_-]", "", msg["id"])[-40:]
        (OUT_DIR / f"{name}.json").write_text(
            json.dumps(email, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        state[msg.get("internetMessageId") or msg["id"]] = msg["receivedDateTime"]

    if messages:
        state_path.parent.mkdir(parents=True, exist_ok=True)
        state_path.write_text(json.dumps(state, indent=2, sort_keys=True), encoding="utf-8")

    github_output = os.environ.get("GITHUB_OUTPUT")
    if github_output:
        with open(github_output, "a", encoding="utf-8") as f:
            f.write(f"novos={len(messages)}\n")


if __name__ == "__main__":
    main()
