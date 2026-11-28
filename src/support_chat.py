from __future__ import annotations

import json
import os
import sys
import time
from dataclasses import dataclass
from typing import Any, Protocol
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


@dataclass(frozen=True)
class TenantAccount:
    tenant_id: str
    account_id: str
    contact_email: str


@dataclass(frozen=True)
class ChatLine:
    visitor_id: str
    text: str


class Transport(Protocol):
    def send(self, method: str, path: str, payload: dict[str, Any]) -> tuple[int, dict[str, Any], dict[str, str]]:
        raise NotImplementedError


class InfraiError(RuntimeError):
    def __init__(self, code: str, detail: Any, status: int) -> None:
        super().__init__(f"Infrai request rejected: {code}")
        self.code = code
        self.detail = detail
        self.status = status


class HttpTransport:
    def __init__(self, key: str, base_url: str = "https://api.infrai.cc/v1") -> None:
        self.base_url = base_url.rstrip("/")
        self.key = key

    def send(self, method: str, path: str, payload: dict[str, Any]) -> tuple[int, dict[str, Any], dict[str, str]]:
        body = json.dumps(payload).encode("utf-8")
        request = Request(
            f"{self.base_url}{path}",
            data=body,
            headers={"Authorization": f"Bearer {self.key}", "Content-Type": "application/json"},
            method=method,
        )
        try:
            with urlopen(request, timeout=20) as response:
                return response.status, json.loads(response.read()), dict(response.headers)
        except HTTPError as error:
            return error.code, json.loads(error.read()), dict(error.headers)
        except URLError as error:
            raise RuntimeError(f"transport error: {error.reason}") from error


class InfraiClient:
    def __init__(self, transport: Transport) -> None:
        self.transport = transport

    def request(self, method: str, path: str, payload: dict[str, Any]) -> dict[str, Any]:
        for attempt in range(3):
            status, envelope, headers = self.transport.send(method, path, payload)
            if envelope.get("ok") is not True:
                error = envelope.get("error", {})
                if status == 429 and attempt < 2:
                    delay = float(headers.get("Retry-After", 2 ** attempt))
                    time.sleep(delay)
                    continue
                raise InfraiError(str(error.get("code", "REQUEST_REJECTED")), error, status)
            if status >= 500 and attempt < 2:
                time.sleep(2 ** attempt)
                continue
            return envelope
        raise RuntimeError("request did not complete")

    def create_channel(self, channel: str) -> dict[str, Any]:
        return self.request("POST", "/realtime/channel/create", {"channel": channel, "type": "private"})

    def issue_token(self, client_id: str, channel: str) -> dict[str, Any]:
        return self.request("POST", "/realtime/token/issue", {"client_id": client_id, "channels": [channel], "capabilities": ["publish"], "ttl_seconds": 900})

    def publish(self, channel: str, event: str, data: dict[str, Any], account_id: str) -> dict[str, Any]:
        return self.request("POST", "/realtime/publish", {"channel": channel, "event": event, "data": data, "account_id": account_id})

    def send_email(self, to: str, subject: str, body: str) -> dict[str, Any]:
        return self.request("POST", "/email/send", {"to": to, "subject": subject, "body": body})


class SupportChat:
    def __init__(self, client: InfraiClient) -> None:
        self.client = client

    def start(self, account: TenantAccount, visitor_id: str) -> str:
        channel = f"tenant:{account.tenant_id}:support"
        self.client.create_channel(channel)
        token = self.client.issue_token(visitor_id, channel)
        return str(token["data"]["token"])

    def leave(self, account: TenantAccount, lines: list[ChatLine]) -> str:
        channel = f"tenant:{account.tenant_id}:support"
        transcript = "\n".join(f"{line.visitor_id}: {line.text}" for line in lines)
        self.client.publish(channel, "visitor.left", {"visitor_id": lines[0].visitor_id, "transcript": transcript}, account.account_id)
        email = self.client.send_email(account.contact_email, f"Support transcript for {account.account_id}", transcript)
        return str(email["data"]["message_id"])


def main() -> None:
    key = os.environ.get("INFRAI_API_KEY")
    if not key:
        raise SystemExit("Set INFRAI_API_KEY before running the example")
    recipient = os.environ.get("SUPPORT_CHAT_RECIPIENT")
    if not recipient:
        raise SystemExit("Set SUPPORT_CHAT_RECIPIENT before running the example")
    workflow = SupportChat(InfraiClient(HttpTransport(key, base_url="https://api.infrai.cc/v1")))
    account = TenantAccount("acme", "acct-42", recipient)
    token = workflow.start(account, "visitor-7")
    message_id = workflow.leave(account, [ChatLine("visitor-7", "How do I invite an admin?"), ChatLine("agent-1", "Open Settings, then Members.")])
    print(json.dumps({"client_token": token, "message_id": message_id}))


if __name__ == "__main__":
    main()
