---
description: "Use when adding or changing application settings: deciding environment variable vs. runtime setting, and adding a runtime setting (app_config table) end to end: schema → settings group → endpoint → frontend card."
applyTo:
  - "app/config.py"
  - "app/schemas.py"
  - "app/services/runtime_settings.py"
  - "app/api/config.py"
  - "app/extensions.py"
  - "frontend/src/components/settings/*.vue"
---

# Application settings

## Which kind of setting?

| Kind | Where | Examples |
|---|---|---|
| **Startup / infrastructure**: needed before the database is reachable, or depends on the deployment (proxy, TLS, volumes) | environment variable, read in `app/config.py` | `MYSQL_*`, `FLASK_SECRET_KEY`, `PUBLIC_URL`, `DATA_DIR`, `SESSION_COOKIE_SECURE`, `CORS_ORIGINS` |
| **Runtime setting**: one current value an admin may change while the app runs | settings group in `app/services/runtime_settings.py` (table `app_config`) | organisation name, handover switch, label printer |
| **List** users add/remove/reorder | `settings` table (category) | repair types, test devices |

Never add a new environment variable for something an admin could change on the
settings page. A runtime setting may name an environment variable that **seeds** it
once (for unattended installs and for migrating a former variable); after the first
start the database is the only source.

## How runtime settings work

- One Pydantic model per group in `app/schemas.py` (types, defaults, validation).
- `SettingsGroup(name, model, env={field: env_var("ENV_VAR")}, secret_fields=...)` in
  `runtime_settings.py`, listed in `GROUPS`. `env_var(..., empty_is_value=True)` when an
  empty variable is a real value; `env_all_set(...)` derives a switch from several
  variables.
- `secret_fields` are stored encrypted (Fernet, key derived from `FLASK_SECRET_KEY`)
  and must never be returned: use a separate response model with `<field>_set: bool`
  (see `OidcSettingsResponse`) and treat an omitted value as "keep".
- `save()` validates the merged group, so `field_validator`s of the group model apply
  (the derived Update model only carries the field constraints).
- Stored as one `app_config` row per field, key `"<group>.<field>"`, value as text
  (`true`/`false` for booleans). `load(group)` parses with the model; missing or
  invalid rows fall back to the defaults.
- `seed_from_environment()` (startup task) writes every missing row once, from the
  mapped variable if set and valid, else the default. No migration is needed for a
  new field. In `compose.yaml` pass seeding variables as `${VAR:-}` (no default), so
  an unset variable stays unset.
- Values are read per request; never cache them in `app.config` or at import/init
  time, so a change applies without a restart.
- A feature is reported in `/config/features` only when it is switched on **and**
  fully configured (e.g. `label_printer_ready()`).

## Adding a field to an existing group

1. Add the field with a default and its limits (`ge`/`le`, `max_length`, `pattern`) to
   the group model in `app/schemas.py`. The `...Update` model is derived from it by
   `settings_update_model()`, so the limits apply there too.
2. Optionally map a seeding variable in the group's `env`.
3. `python scripts/dump_openapi_spec.py`, then `pnpm generate-api` in `frontend/`.
4. Add the input to the group's card under `frontend/src/components/settings/`.
5. Test in `app/tests/test_runtime_settings.py` (roundtrip, validation).

## Adding a new group

1. Model `XyzSettings` in `app/schemas.py` and
   `XyzSettingsUpdate = settings_update_model(XyzSettings, "XyzSettingsUpdate")`;
   register both in `init_swagger()` (`app/extensions.py`).
2. `XYZ = SettingsGroup("xyz", XyzSettings, env={...})` and add it to `GROUPS`.
3. Routes in `app/api/config.py`, following `/config/security`: `GET` and
   `PUT /config/xyz`, both `@admin_required` unless non-admins need the values, body
   `$ref: '#/definitions/XyzSettingsUpdate'`; the bodies are
   `_settings_response(XYZ)` and `_update_settings(XYZ, XyzSettingsUpdate)`; pass
   `respond`/`check` for a custom response or a cross-field check (see `/config/oidc`).
4. Consumers call `runtime_settings.load(runtime_settings.XYZ)` where they need it.
5. Regenerate the API client, add a card component (see
   `LabelPrinterSettingsCard.vue`; call `configStore.clear()` after saving when it
   affects `/config/features`).
6. Document it in `docs/CONFIGURATION.md`; if it replaces an environment variable,
   mark the variable as "seeds once" in `.env.example` and `compose.yaml`.

## Checklist

- [ ] No new environment variable for a value admins could change at runtime
- [ ] Model with limits + derived Update model in `app/schemas.py`, registered in Swagger (new groups)
- [ ] Group in `runtime_settings.GROUPS`, seeding variable mapped if it replaces one
- [ ] Values loaded per request, not at app init
- [ ] OpenAPI spec and frontend client regenerated
- [ ] Settings card updated, tests added, docs updated
