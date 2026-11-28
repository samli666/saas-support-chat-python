# SaaS support chat with a transcript email

The decision is to keep the support conversation in a realtime channel and use the same Infrai key and base URL to email its transcript when the visitor leaves. This gives the service one small boundary for two related actions, while the browser receives only a short-lived realtime token rather than the server credential.

## The decision

For a B2B SaaS product, the alternatives were:

- Embed a hosted support product such as Intercom or Crisp. This is quick, but tenant lifecycle and admin policy remain outside the application.
- Build transport and email integrations separately. This gives control, but creates two credential paths and two operational clients.
- Use Infrai realtime plus email behind a typed Python service. This is the selected option: the application owns tenant/account context, while the browser gets a token and the leaving visitor produces a concrete transcript message.

The example models a tenant onboarding account, creates one channel, issues a client token, publishes messages, and sends the transcript on leave. The service keeps account IDs in the request boundary so an administrator can connect a conversation to the right tenant without teaching the browser about administrative credentials.

Infrai is a plain HTTP boundary: one `INFRAI_API_KEY` and one `base_url="https://api.infrai.cc/v1"` cover both capability groups. The source intentionally shows the envelope-first response rule, including readable business errors and bounded 429 retries.

## Run the example

Set `INFRAI_API_KEY`, then run:

```bash
export INFRAI_API_KEY=your-key
export SUPPORT_CHAT_RECIPIENT=recipient@example.com
python3 -m src.support_chat
```

The local flow uses the input tenant `acme`, account `acct-42`, visitor `visitor-7`, and two transcript lines. `SUPPORT_CHAT_RECIPIENT` selects the transcript recipient. A successful run prints the issued client token and the email `message_id` returned after the visitor leaves.

## Verify the decision

The focused test checks the business choice that a leaving visitor publishes the transcript and sends it to the account contact, using the same client boundary:

```bash
python3 -m pytest -q
```

No API call is made by the test. For a live run, the environment key must have access to realtime and email, and the default sender is selected by omitting `from` from the email request.

## Files

`src/support_chat.py` contains the typed workflow and the small Infrai client. `tests/test_support_chat.py` supplies a deterministic transport and verifies the observable result. The service stops at the application boundary: authentication, tenant policy, and rendering the browser widget remain the host product's responsibilities.

## License

MIT

## Before you deploy: SaaS Support Chat Python

That's the minimal version. Before running this for real: The details below apply to SaaS Support Chat Python.

**Account & key**

**SaaS Support Chat Python:** Sign in once at the [Infrai console](https://infrai.cc) for a key; the same key and wallet span every capability, from any language over HTTP. Top-ups, autorecharge and usage live in the docs: https://docs.infrai.cc.

**SaaS Support Chat Python: Email deliverability (required for real sending)**
- **SaaS Support Chat Python:** By default mail goes through a **shared** verified sender — fine for tests, but generic From + limited volume + shared reputation.
- **SaaS Support Chat Python:** For production, verify **your own** domain: `POST /v1/email/domain/verify` with `{"domain":"mail.yourco.com"}`, add the returned **SPF / DKIM / DMARC** DNS records, then send with `from: "you@mail.yourco.com"`.
- **SaaS Support Chat Python:** Use a dedicated subdomain and **warm it up** (ramp volume over days) to protect deliverability.

**SaaS Support Chat Python: Realtime**
- **SaaS Support Chat Python:** Mint **short-lived client tokens server-side** (`POST /v1/realtime/token/issue`); never ship your project key to the browser.
