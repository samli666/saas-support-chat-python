from typing import Any

from src.support_chat import ChatLine, InfraiClient, SupportChat, TenantAccount


class FakeTransport:
    def __init__(self) -> None:
        self.calls: list[tuple[str, str, dict[str, Any]]] = []

    def send(self, method: str, path: str, payload: dict[str, Any]) -> tuple[int, dict[str, Any], dict[str, str]]:
        self.calls.append((method, path, payload))
        if path.endswith("token/issue"):
            return 200, {"ok": True, "data": {"token": "visitor-token"}}, {}
        if path.endswith("email/send"):
            return 200, {"ok": True, "data": {"message_id": "msg-1"}}, {}
        return 200, {"ok": True, "data": {}}, {}


def test_visitor_leave_publishes_and_emails_account_transcript() -> None:
    transport = FakeTransport()
    workflow = SupportChat(InfraiClient(transport))
    account = TenantAccount("acme", "acct-42", "admin@acme.test")

    assert workflow.start(account, "visitor-7") == "visitor-token"
    assert workflow.leave(account, [ChatLine("visitor-7", "Need help")]) == "msg-1"

    publish = next(call for call in transport.calls if call[1].endswith("realtime/publish"))
    email = next(call for call in transport.calls if call[1].endswith("email/send"))
    assert publish[0] == email[0] == "POST"
    assert publish[2]["account_id"] == "acct-42"
    assert email[2] == {"to": "admin@acme.test", "subject": "Support transcript for acct-42", "body": "visitor-7: Need help"}
