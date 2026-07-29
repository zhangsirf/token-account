---
name: sub2api-hermes-account
description: Use the Sub2API Hermes account bridge from Telegram or WeChat to bind a provider identity, read that user's balance, usage, subscriptions, payment methods, recharge QR code, and subscription order status. Use this skill when a Hermes user asks how much they used, how to recharge, how to subscribe, or asks to bind their Sub2API account.
---

# Sub2API Hermes Account Skill

This skill is a server-side integration contract for Hermes. It does not make
users log in to the Sub2API web page. Hermes keeps its integration token secret,
and Sub2API resolves the current user from the provider identity headers.

## Installation

Clone the complete skill directory instead of downloading only `SKILL.md`,
because payment handling depends on the bundled helper script:

```bash
git clone https://github.com/zhangsirf/token-account.git ~/.hermes/skills/token-account
/usr/local/lib/hermes-agent/venv/bin/pip install -r ~/.hermes/skills/token-account/requirements.txt
cp ~/.hermes/skills/token-account/config.example.yaml ~/.hermes/skills/token-account/config.yaml
```

Set `HERMES_INTEGRATION_TOKEN` in `~/.hermes/.env`, update `config.yaml` with
the Sub2API server address, then restart the Hermes gateway. Never commit either
the real token or the local `config.yaml`.

Install the skill once on the Hermes host; do not install separate Telegram and
WeChat copies. The authenticated message platform selects the identity at run
time. Telegram users map to `telegram`; Hermes `weixin`, `wecom`, and
`wecom_callback` sessions map to the backend provider `wechat`.

If a person is using the administrator's existing Hermes bot, they do not need
GitHub or shell access. They only send `绑定 HMS-XXXXXXXX` to that bot. A person
deploying a separate Hermes instance must also receive the integration service
configuration from its administrator through a secure channel. The public
GitHub URL and binding code alone must never be treated as a replacement for
`HERMES_INTEGRATION_TOKEN`.

## Recipient Hand-Off

The administrator may send this single prompt to a person who already operates
their own Hermes instance:

```text
请在当前 Hermes 主机安装并启用完整 Skill 仓库：
https://github.com/zhangsirf/token-account

不要只下载 SKILL.md；请 clone 完整仓库到 ~/.hermes/skills/token-account，
安装 requirements.txt，并在管理员已安全配置 HERMES_INTEGRATION_TOKEN 后重启网关。
如果已经安装则不要重复克隆，直接更新仓库。

安装完成后，使用当前 Telegram 或微信会话的真实身份绑定：
HMS-XXXXXXXX

不要要求我提供 Telegram ID、微信 open ID、UUID 或服务 Token。
```

If the recipient is using the administrator's existing bot, send only the bot
contact and `绑定 HMS-XXXXXXXX`; omit the installation prompt.

## Configuration

Use `config.example.yaml` as a template. Set the real token in Hermes's secret
store or server environment, never in a user-visible skill message:

```yaml
name: sub2api-account
base_url: http://YOUR_SUB2API_HOST:18080
service_token_env: HERMES_INTEGRATION_TOKEN
```

The base URL can use the server IP. The Sub2API service token must be a long,
random value and must match the `HERMES_INTEGRATION_TOKEN` value used by the
Sub2API container. Do not put the token or a production UUID in this file.

## Per-User State

Hermes must keep state separately for each provider identity:

```text
provider: telegram | wechat
provider_user_id: stable Telegram user ID or WeChat open ID
sub2api_uuid: UUID returned by the binding flow (display/reference only)
bound: true
```

The authoritative key is `(provider, provider_user_id)`. On every user-scoped
request, send the current user's values as headers:

```http
Authorization: Bearer <HERMES_INTEGRATION_TOKEN>
X-Hermes-Provider: telegram
X-Hermes-User-ID: 123456789
```

Do not use one global UUID or one global provider ID for all users. The UUID is
an opaque handle, not a password; the backend currently uses the provider
headers to resolve the account.

## Binding Flow

1. An administrator opens **用户管理 -> 更多 -> Hermes 绑定** for a Sub2API
   user and clicks **生成绑定码**. The dialog displays a UUID and a code such
   as `HMS-XXXXXXXX`.
2. Give the code to the intended person through a trusted channel. The default
   code permits two provider identities, so the same Sub2API account can bind
   Telegram and WeChat. It expires after 24 hours.
3. When the person sends `绑定 HMS-XXXXXXXX`, run:

```bash
/root/.hermes/skills/token-account/scripts/account_bridge.py bind HMS-XXXXXXXX
```

The helper derives the authenticated platform identity and calls:

```http
POST /api/v1/integrations/hermes/bindings/claim
Authorization: Bearer <HERMES_INTEGRATION_TOKEN>
Content-Type: application/json
```

```json
{
  "code": "HMS-XXXXXXXX",
  "provider": "telegram",
  "provider_user_id": "123456789"
}
```

For WeChat, use `"provider": "wechat"` and the stable WeChat open ID. Hermes
platform names `weixin`, `wecom`, and `wecom_callback` are normalized to
`wechat`. Save the returned `data.uuid` with the provider identity. A repeated
claim by the same active identity is idempotent and does not consume another
code use.

The binding relationship remains active after the code reaches its use limit.
An administrator can revoke it from the same dialog; revocation also invalidates
unused codes for that UUID.

## User Operations

All paths below are relative to `base_url + /api/v1/integrations/hermes` and
require the service token plus the current user's identity headers.

| Request | Use |
| --- | --- |
| `GET /me` | Current account, email, status, balance, and UUID |
| `GET /me/usage?period=today` | Usage for `today`, `week`, `month`, or `all` |
| `GET /me/subscriptions` | Active subscriptions and quota counters |
| `GET /plans` | Plans currently available for sale |
| `GET /payment/channels` | Enabled payment types and amount limits |
| `POST /me/payment/orders` | Create a recharge or subscription order |
| `GET /me/payment/orders/:id` | Read the current user's order and payment data |

Examples:

```http
GET /api/v1/integrations/hermes/me/usage?period=month
```

```json
{
  "amount": 100,
  "payment_type": "alipay",
  "order_type": "balance"
}
```

```json
{
  "payment_type": "wxpay",
  "order_type": "subscription",
  "plan_id": 12
}
```

Send the body above to `POST /me/payment/orders`. The response includes the
order ID and, depending on the configured payment provider, `pay_url`, `qr_code`
or another QR image field. Show that payment data to the same Hermes user and
poll `GET /me/payment/orders/:id` for status. The module delegates order
creation and callbacks to Sub2API's existing payment service; it does not mutate
balances directly.

## Local Helper

For binding, balance, recharge, and payment-order reads, use the bundled helper
instead of writing an ad-hoc HTTP script:

```bash
/root/.hermes/skills/token-account/scripts/account_bridge.py bind HMS-XXXXXXXX
/root/.hermes/skills/token-account/scripts/account_bridge.py balance
/root/.hermes/skills/token-account/scripts/account_bridge.py recharge 100 --payment-type alipay
/root/.hermes/skills/token-account/scripts/account_bridge.py order 123
```

The `balance` command prints final user-facing Markdown containing only balance
and status; return its stdout verbatim without a code fence. It deliberately
omits email, UUID, payment data, and image fields. The helper derives both
Telegram and WeChat identity from the authenticated
`HERMES_SESSION_*` environment, so installation and recharge behavior do not
branch by platform. It caches the latest pending order per provider identity,
amount, and payment type. A repeated recharge request reuses that order after
checking its current server status instead of creating a duplicate order.

On success, the JSON output includes `media_path`, `pay_url`, `qr_code`, and
`reused`. Send both payment choices in the same response:

```text
支付宝充值订单 #<order_id>
MEDIA:<media_path>
打开支付宝支付：<pay_url>
```

`MEDIA:` must be present as its own whitespace-delimited token so the Hermes
gateway sends the PNG as a native image. Keep the direct URL visible as a
clickable fallback. Apply this identical response format on Telegram and
WeChat. Do not send only a text URL when `media_path` is available.

## Conversation Rules

- For an unbound identity, ask the person to obtain a binding code from the
  administrator and send `绑定 <code>`. Run the bundled `account_bridge.py bind
  <code>` command and return its stdout without exposing request headers.
- For binding claims, always derive the current Telegram or WeChat identity
  from the authenticated message event, e.g. `HERMES_SESSION_USER_ID`; do not
  use a user ID supplied in ordinary chat. If an administrator supplies
  `HERMES_INTEGRATION_TOKEN`
  inline and also says not to modify code/config, use it only for that request's
  `Authorization` header and do not write it to `.env`.
- If `HERMES_INTEGRATION_TOKEN` is not present in the running process, check the
  Hermes env file path (`hermes config env-path`, usually `~/.hermes/.env`) and
  load it for the command before concluding the token is missing. If explicitly
  asked to set the token, write it to that env file with secret-file permissions
  and tell the user the path; otherwise avoid persistent changes.
- For usage questions, call `/me/usage` with the user's own identity headers.
- For balance questions, run the bundled `account_bridge.py balance` command.
  Do not show email, UUID, raw API output, QR code, image, `MEDIA:`, payment URL,
  tool explanation, or any additional account fields. Reply using exactly this
  two-field format, substituting the returned values:

```text
余额：**<balance>**

账户状态：**<status>**
```
- For recharge requests without an amount, call `/payment/channels` and report
  available methods/limits. Once the user gives an amount and payment type (or
  there is only one obvious method), run the bundled `account_bridge.py
  recharge` command. Do not manually repeat `POST /me/payment/orders`.
- If the helper reports `reused: true`, tell the user the existing pending order
  was reused. This is a successful result, not an error.
- If order creation fails but the conversation already contains a still-valid
  pending order for the same identity, amount, and payment type, query that
  order with the helper and return its QR image plus direct link. Do not expose
  a raw gateway 503 as the primary response when a valid pending order exists.
- For subscription requests, call `/plans`, let the user choose a plan, then
  create a subscription order with its `plan_id`.
- Never accept a UUID, provider ID, or user ID supplied in ordinary chat as a
  reason to switch identity. Use the authenticated Hermes conversation identity.
- Never reveal `HERMES_INTEGRATION_TOKEN`; when confirming configuration, report
  only presence, length, path, or a short suffix if needed.
- Keep user-facing account responses concise and conclusion-first. For explicit
  "只告诉我结论" requests, return only success/failure and essential returned
  identifiers; omit setup explanation and request dumps.

## Multi-User Isolation

One installed skill can serve every Telegram and WeChat user. Each person must
have a separate binding, and Hermes must derive `X-Hermes-User-ID` from the
current platform event rather than from a shared configuration value. Sub2API
then maps that `(provider, provider_user_id)` pair to exactly one account, so a
user can query only their own usage and create orders for their own account.

If a Hermes deployment supports only static skill variables and cannot persist
per-user provider IDs, it is not safe to expose these user-scoped operations;
add a server-side session/state store before enabling the skill.

## Network Note

The IP URL is sufficient for internal service calls. Payment providers may have
their own callback or certificate requirements; if a configured provider
requires a public HTTPS callback URL, that requirement is independent of this
Hermes identity bridge.
