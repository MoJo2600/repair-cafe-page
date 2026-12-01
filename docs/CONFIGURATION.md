# Configuration

The backend is configured through environment variables. With Docker Compose they go
into `.env` (template: [`.env.example`](../.env.example)) and are passed on in
[`compose.yaml`](../compose.yaml). Recreate the backend after a change:
`docker compose up -d --force-recreate backend`.

Values that admins change at runtime (organisation name and website, optional
features, label printer, logo, PDF templates, celebration sound, dropdown values, test
devices) are not environment variables; they live in the database and `/data` and are
edited under **Einstellungen**. They apply without a restart.

Some runtime settings used to be environment variables (see [Login limits](#login-limits)
and [Label printer](#label-printer)).
These variables are now **only read once**: on the first start after an update, every
setting that is not yet in the database is taken from its variable (or the default).
After that the database wins and the variable is ignored; the backend logs a warning
when the variable is set to a different value than the stored setting.

Defaults below are the application defaults. Where `compose.yaml` passes a different
default, it is noted.

## Database

| Variable | Default | Purpose |
|---|---|---|
| `MYSQL_HOST` | `db` | MariaDB host |
| `MYSQL_PORT` | `3306` | port (migrations only; the app always uses 3306) |
| `MYSQL_DATABASE` | `repaircafepage` | database name |
| `MYSQL_USER` | `root` (compose: `repaircafe`) | user |
| `MYSQL_PASSWORD` | `mariadb` | password — always set it |
| `MYSQL_ROOT_PASSWORD` | — | MariaDB root password, used by the `db` container only |
| `DATABASE_URL` | — | full SQLAlchemy URL; overrides all `MYSQL_*` (used by tests, e.g. `sqlite://`) |

The `MYSQL_*` values create the database and user on the first start of an empty
`db_data` volume. Changing them later does not change the existing accounts.

## Application

| Variable | Default | Purpose |
|---|---|---|
| `FLASK_SECRET_KEY` | — | **required in production.** Signs sessions and keys the PIN hashes. At least 32 characters; generate with `openssl rand -hex 32`. Changing it logs everyone out and invalidates all PINs |
| `FLASK_ENV` | `prod` (compose: `production`) | `development`/`dev` enables debug mode and a random secret key if none is set |
| `PUBLIC_URL` | empty | URL as seen by the browser, without trailing slash. Required for SSO; QR codes on labels link to it (empty: the address the label was printed from). Shown read-only under Einstellungen |
| `SESSION_COOKIE_SECURE` | `true` in production, `false` in development | `true` for HTTPS. Over plain HTTP set `false` (compose default), or the session cookie is never sent back |
| `DATA_DIR` | `<repo>/data` (container: `/data`) | persistent attachments, logo, celebration sound |
| `CORS_ORIGINS` | empty | comma-separated exact origins for a separately hosted frontend. Not needed with the nginx / Vite proxy; not forwarded by `compose.yaml` |
| `CREATE_TABLES_ON_STARTUP` | unset | `1` runs `db.create_all()` on start. Not needed; migrations create the schema |

## Login (OIDC / SSO)

SSO is enabled when `OIDC_ISSUER`, `OIDC_CLIENT_ID`, `OIDC_CLIENT_SECRET` and
`PUBLIC_URL` are all set. Details and claim behaviour: [AUTHENTICATION.md](AUTHENTICATION.md).

| Variable | Default | Purpose |
|---|---|---|
| `OIDC_ISSUER` | empty | issuer URL (discovery at `<issuer>/.well-known/openid-configuration`) |
| `OIDC_CLIENT_ID` | empty | client ID |
| `OIDC_CLIENT_SECRET` | empty | client secret |
| `OIDC_SCOPES` | `openid email profile` | space-separated scopes |
| `OIDC_ADMIN_CLAIM` | `repaircafe_admin` | boolean admin claim; empty disables the mapping |
| `OIDC_GROUPS_CLAIM` | `groups` | group-list claim; empty disables it |
| `OIDC_DENIED_GROUPS` | empty | comma-separated groups whose login is refused |
| `OIDC_PIN_CLAIM` | `pin_code` | six-digit PIN claim (only when the PINs come from the provider) |

## PINs

Who owns the PINs is chosen under **Einstellungen → Anmeldung → PIN-Verwaltung**;
switching deletes all stored PINs ([AUTHENTICATION.md](AUTHENTICATION.md#switching-pin-mode)).

| Variable | Default | Purpose |
|---|---|---|
| `PIN_MODE` | unset | seeds the mode on the very first start only: `local` (users generate their PIN in the profile) or `oidc` (PIN comes from the identity provider). Unset: `oidc` if SSO is configured or PINs already exist, else `local` |
| `PIN_MODE_RESET_ACK` | — | no longer used; ignored with a warning |

## Login limits

Configured under **Einstellungen → Anmeldung → Anmeldeschutz**, together with the PIN
auto-lock time (default 60 s, 15–3600 s). Every value has bounds, so the protection
cannot be switched off or set to lock everyone out. Password login failures are
counted in memory by the single Gunicorn worker and reset on restart.

The following variables only seed these settings once (see above); a value outside
the bounds is replaced by the default:

| Variable | Seeds | Default | Bounds |
|---|---|---|---|
| `PIN_MAX_FAILED_PER_SESSION` | wrong PINs per browser session before it is logged out (60 s pause after every 3) | `5` | 3–20 |
| `PIN_MAX_FAILED_PER_ACCOUNT` | wrong PINs per primary login account within the window | `5` | 3–50 |
| `PIN_MAX_FAILED_GLOBAL` | wrong PINs across all sessions within the window; then PIN unlock pauses for everyone | `15` | 5–200 |
| `PIN_RATE_WINDOW_MINUTES` | window for the account and global PIN limits | `15` | 1–1440 |
| `LOGIN_MAX_FAILED_PER_IP` | failed password logins per client IP within the window | `10` | 3–200 |
| `LOGIN_MAX_FAILED_PER_USER` | failed password logins per username within the window | `5` | 3–50 |
| `LOGIN_RATE_WINDOW_MINUTES` | window for the password login limits | `15` | 1–1440 |

## Label printer

Configured under **Einstellungen → Werkstatt → Etikettendrucker** (switch, CUPS queue,
optional print server). Setup of CUPS itself: [CUPS_NETWORK_SETUP.md](CUPS_NETWORK_SETUP.md).

The following variables only seed these settings once (see above):

| Variable | Seeds | Default |
|---|---|---|
| `LABEL_PRINTER_ENABLED` | Etikettendruck aktivieren | `false` |
| `LABEL_PRINTER_NAME` | Druckerwarteschlange (`lpstat -p`) | `SLP650` |
| `CUPS_SERVER` | CUPS-Druckserver, e.g. `192.168.178.223:631` (passed to `lp -h`) | empty: host socket |

A `CUPS_SERVER` variable left in the backend environment no longer affects printing.
