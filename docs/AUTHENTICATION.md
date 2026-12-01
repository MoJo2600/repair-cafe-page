# Authentication

Everyone logs in with a primary login — a local password or SSO. On shared workshop
PCs, helpers then switch the logged-in session to themselves with a six-digit PIN.
Variable reference: [CONFIGURATION.md](CONFIGURATION.md#login-oidc--sso).

## Accounts and roles

| Role | Can |
|---|---|
| Helper (Reparateur) | everything around repairs, customers, logs, VDE tests, labels; own profile and PIN |
| Admin | additionally: users, settings, templates, deleting repairs and customers, export, style guide |

Accounts are either **local** (username + password, managed under **Benutzer**) or
**SSO** (created on first SSO login, linked by the OIDC subject).

Local accounts also have separate `is_approved` and `is_active` states. Approval is
an administrator decision; active/disabled remains the independent account switch.
Existing accounts and accounts created or adopted during an SSO login are approved.
Deactivating an account or revoking its approval ends its existing sessions on the
next request.

On the first start an admin `admin` with a random password is created (printed to the
backend log). Reset: [DEPLOYMENT.md](DEPLOYMENT.md#admin-password-reset).

Sessions are HTTP-only cookies (`SameSite=Lax`). State-changing API requests from
other origins are rejected.

## Local login

Without OIDC settings everyone logs in with username and password. Failed attempts
are limited per IP and per username (Einstellungen → Anmeldung).

When OIDC is disabled, `POST /api/auth/register` accepts a unique username, first and
last name, valid e-mail and a password of at least eight characters. Registration
creates an **active but unapproved** account, returns `201`, and does not log the
browser in. Pending users cannot use password login until an administrator sets
`is_approved` to `true` under user management. There is no e-mail verification step.
Registration is unavailable while OIDC is enabled.

- A taken username returns `409`. A taken e-mail address returns the same `201` as a
  new registration but creates nothing, so the form does not reveal which addresses
  have an account.
- Every attempt counts against the per-IP / per-e-mail limits of Einstellungen →
  Anmeldung (separate counter from the login); beyond that the endpoint answers `429`.
- Administrators can reject a pending registration
  (`DELETE /api/users/<id>/registration`), which deletes the account. Approved or
  SSO-linked accounts and accounts that are already referenced can only be deactivated.

`GET /api/auth/config` exposes `oidc_enabled` and
`registration_enabled = !oidc_enabled` to the login UI.

Authenticated local users can update their username, first name, last name and e-mail
through `PUT /api/auth/me`; this endpoint cannot change role, approval, active state
or password. Usernames are immutable while OIDC is enabled. Name and e-mail of
OIDC-linked users are provider-managed and can be changed neither by the users
themselves nor by administrators.

## SSO (OIDC)

Any provider with discovery and the authorization code flow works (tested with
Authentik).

1. Set `PUBLIC_URL` in `.env`, use HTTPS and `SESSION_COOKIE_SECURE=true`.
2. Register an OIDC application at the provider with the redirect URI
   `<PUBLIC_URL>/api/auth/oidc/callback` (shown on the settings page).
3. Log in as a local admin and open **Einstellungen → Anmeldung → Single Sign-on**:
   enter the issuer URL, check it with **Verbindung testen**, enter client ID and
   secret, switch SSO on and save. It applies to the next login, without a restart.

The client secret is stored encrypted (key derived from `FLASK_SECRET_KEY`) and never
shown again; leave the field empty to keep it. If `FLASK_SECRET_KEY` changes, the
secret cannot be decrypted any more and has to be entered again.

While SSO is active, password login is only available to **local admins** as a
break-glass option, so a broken SSO configuration can always be fixed. SSO can only
be switched on when issuer, client ID, secret and `PUBLIC_URL` are set. Accounts
created by SSO have no password: if SSO is switched off, they cannot log in.
All SSO-created or adopted accounts are approved. When SSO adopts a still unapproved
self-registration, its password is removed, since whoever registered it never proved
to own the e-mail address. On every SSO login the provider's
standard `given_name` and `family_name` claims take precedence. If they are not
present, `name` is split at its first whitespace; the entire remainder is retained
as the surname. If all name claims are absent, stored names are preserved.
`preferred_username` is used only when a new account is created and is not
synchronized later.

On the first start the settings are taken once from `OIDC_ISSUER`, `OIDC_CLIENT_ID`,
`OIDC_CLIENT_SECRET` (SSO is switched on when all three are set), `OIDC_SCOPES` and
the claim variables below; afterwards these variables are ignored.

Inside the [workshop network](#workshop-network) login requests fresh authentication
(`prompt=login`), so on a shared PC the next person cannot reuse the previous person's
provider session. From outside (personal devices, Cloudflare Access that just logged in
at the provider) the provider session is reused, so there is only one login.

### Claims

Claim names refer to top-level claims and are set under **Scopes, Claims und Gruppen**
on the settings page. Set an optional mapping to empty to disable it.
`sub`, `email`, `name` and `preferred_username` have their usual meaning.

| Claim | Effect |
|---|---|
| Admin-Claim (`repaircafe_admin`) | admin if boolean `true` or the string `"true"`; any other value means non-admin. Synchronized on every login |
| Gruppen-Claim (`groups`) + Gesperrte Gruppen | login refused if the user is in a denied group (deny-list; empty = no restriction) |
| PIN-Claim (`pin_code`) | the user's PIN, only when the PINs come from the provider |

If the admin or PIN claim is **missing** from the token (usually because its scope is
not in the scopes), the stored admin flag and PIN are kept and a warning is logged.
A PIN claim that is present but empty or invalid removes the stored PIN.

User list responses for non-admins contain only active, approved accounts, so pending
registrations are visible only to administrators until approval.

Switching to a different issuer for an existing database needs a deliberate account
migration: subjects are not re-linked across issuers.

### Example: easyVerein via Authentik

| Field | Value |
|---|---|
| Scopes | `openid email profile repaircafe` |
| PIN-Claim | `door_code` |
| Admin-Claim | `repaircafe_admin` |
| Gruppen-Claim | `groups` |
| Gesperrte Gruppen | `Kind` |

Then set **PIN-Verwaltung** to "Beim Identitätsanbieter" (see [PINs](#pins)). For a
standard provider without a PIN claim keep "In dieser Anwendung" and the default scopes.

## PINs

Each user can have one six-digit PIN (leading zeros allowed). PINs are unique and
stored only as hashes keyed with `FLASK_SECRET_KEY` — never in plain text, never in
user lists or profile data. Keep the secret key stable: changing it invalidates all
PINs.

There are two deployment-wide modes; exactly one is active. It is chosen under
**Einstellungen → Anmeldung → PIN-Verwaltung**.

**In dieser Anwendung (`local`)** — users open their profile (their name in the sidebar) and
generate a PIN. It is shown once and cannot be retrieved later; a forgotten PIN is
replaced, with confirmation. Nothing is generated automatically. Provider PIN claims
are ignored.

**Beim Identitätsanbieter (`oidc`)** — the PIN comes from the PIN claim and is refreshed on every
SSO login. Generating PINs in the profile (and through the API) is disabled; users look
up their PIN at the provider (e.g. their easyVerein profile). If a provider reassigns a
PIN, it is removed from its previous holder. There is no local fallback.

### Switching PIN mode

**Switching deletes all stored PINs.** On the settings page choose the other mode,
click **Umstellen** and confirm; the dialog shows how many PINs will be deleted.
Back up the database first if you might want them back. The switch is atomic and
takes effect immediately for all users; accounts and sessions are kept. Local users
generate new PINs; provider PINs return at the next SSO login. Switching to the
provider requires SSO to be configured.

On the very first start the mode is taken from `PIN_MODE` (`local` or `oidc`) if set.
Without it, every fresh installation defaults to `local`, including when SSO is
configured or existing PIN hashes are present. Choose `oidc` explicitly in the
environment for the first start or switch modes in the settings page. After that
`PIN_MODE` is ignored (with a warning in the log if it differs), and
`PIN_MODE_RESET_ACK` is no longer used.

## PIN lock and unlock

On a shared PC the session locks itself after **60 seconds** (adjustable under
Einstellungen → Anmeldung) without activity (or
with the lock button). The lock screen shows a dashboard and a PIN keypad. Entering
any active helper's PIN switches the session to that helper; the primary login stays.
Auto-lock can be switched off per browser session, e.g. on a personal device.

Because the PIN may also be a member's door code, lock and unlock are only offered
**inside the [workshop network](#workshop-network)**. Requests from outside get no lock
button, no idle lock and no PIN unlock. A session that was locked in the workshop and
is then opened from outside must log in again.

### Workshop network

Set under **Einstellungen → Anmeldung → Werkstattnetz**; the card shows your own IP
and whether it counts as workshop. A request is outside the workshop when

- **Zugriffe über Cloudflare gelten als extern** is on (default) and it carries a
  header the Cloudflare edge sets (`Cf-Ray`, `Cf-Connecting-Ip`,
  `Cf-Access-Jwt-Assertion`). A client cannot remove these; adding them on the LAN only
  disables PIN unlock for itself. Without Cloudflare the switch has no effect.
- **IP-Bereiche** are set (CIDR, e.g. `192.168.178.0/24`) and its client IP is in none
  of them. Empty means every address counts as workshop.

The client IP is the address the frontend nginx reports: the `X-Real-IP` set by a
reverse proxy in a private network in front of it (Nginx Proxy Manager sets the real
visitor, also `CF-Connecting-IP` behind a Cloudflare tunnel), otherwise the direct
peer. If a proxy in front does not forward the real IP, every request seems to come
from the proxy; check the shown IP before relying on the ranges.

Wrong PINs are limited (defaults; adjustable under Einstellungen → Anmeldung):

- per browser session: logged out after 5 wrong PINs, with a 60 s pause after every 3,
- per primary login account: 5 within 15 minutes, across all its browsers,
- globally: 15 within 15 minutes, then PIN unlock pauses for everyone.

While a limit applies, even a correct PIN is rejected. The primary login keeps
working.
