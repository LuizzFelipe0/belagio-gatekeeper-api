# Belagio Gatekeeper API

FastAPI service for manually issuing app licenses, activating one device per license, and validating access for Belagio desktop and mobile apps. Payments are handled outside this API.

## Run locally

Requirement: `uv`.

1. Open PowerShell in the repository folder and confirm `uv --version` works.
2. Start the API:

   ```powershell
   uv run python scripts/run_local.py
   ```

On the first run, the command asks for a database URL. Press Enter to use local SQLite, or provide a supported SQLAlchemy database URL. It creates `.env` with an admin token and signing keys, then applies any pending Alembic migrations. On later runs, it keeps `.env` and the keys unchanged, checks for pending migrations, and starts the API. Configure `.env` manually if you need to change the database URL later.

The local SQLite database is `belagio_gatekeeper.db` and is ignored by Git. The API runs at `http://127.0.0.1:8000`; interactive documentation is at `/docs`. Keep `.env` private. On Render, set the same values as environment secrets and run migrations as part of deployment rather than using the local development launcher.

## Test with Bruno

This walkthrough uses the Bruno desktop app. Start the API with the command above and leave its terminal running.

1. In Bruno, create a collection named `Belagio Gatekeeper API` and an environment named `Local`.
2. Add these environment variables to `Local`:

   | Variable | Value |
   | --- | --- |
   | `baseUrl` | `http://127.0.0.1:8000` |
   | `adminToken` | The `ADMIN_TOKEN` value from `.env` |

3. Create a `GET` request to `{{baseUrl}}/health` and send it. The response should be `{"status":"ok"}`.
4. Create a `POST` request to `{{baseUrl}}/admin/apps`. In **Auth**, choose **Bearer Token** and enter `{{adminToken}}`. In **Body**, choose JSON and send:

   ```json
   {
     "slug": "disk-ressurect",
     "name": "Disk Ressurect",
     "description": "Belagio data recovery application"
   }
   ```

   Save the returned `id` and `slug`; they are needed to issue a license. If you already created this slug, use `GET {{baseUrl}}/admin/apps` with the same bearer token and copy the existing values.

5. Create a `POST` request to `{{baseUrl}}/admin/licenses`, again using Bearer Token `{{adminToken}}`. Send this JSON, replacing `<APP_ID>` with the app UUID:

   ```json
   {
     "app_id": "<APP_ID>",
     "term": "3_months",
     "notes": "Bruno manual test"
   }
   ```

   The response contains `id` and `code`. Save both: the code is shown only when the license is issued. Accepted terms are `1_month`, `3_months`, `6_months`, `12_months`, and `lifetime`.

6. Create a `POST` request to `{{baseUrl}}/licenses/redeem`. It does not need admin authentication. Send:

   ```json
   {
     "code": "<LICENSE_CODE>",
     "app_slug": "disk-ressurect",
     "device_id": "bruno-device-001"
   }
   ```

   A valid response contains an offline token and the license expiration. Keep using the same `device_id` for this license.

7. Create a `POST` request to `{{baseUrl}}/licenses/validate` with the same JSON. It should return `"valid": true`. Try a different device ID to see the single-device restriction.

Admin calls use the header `Authorization: Bearer <ADMIN_TOKEN>`. To cancel the license, send `POST {{baseUrl}}/admin/licenses/<LICENSE_ID>/cancel` with that header and JSON `{"reason":"Manual replacement"}`. You can list apps and licenses with `GET {{baseUrl}}/admin/apps` and `GET {{baseUrl}}/admin/licenses`.

The Python names follow the MWU structure using Python conventions: classes use `PascalCase`, while functions, methods, and variables use `snake_case` (for example, MWU's `getAll` becomes `get_all`). FastAPI route handlers serve as the controller layer; services and repositories keep their responsibilities separate.

`DATABASE_URL` selects the SQL database. SQLite is the current local default. PostgreSQL URLs use the bundled Psycopg driver, so a Supabase PostgreSQL connection URL can be supplied during first-run setup or through the Render environment. A document database such as Firebase/Firestore needs a separate repository adapter; it is not a drop-in URL change.

## License lifecycle

- An operator creates an app under `/admin/apps` and issues a license under `/admin/licenses` using the admin bearer token.
- The issue response shows the plaintext code once. Only its SHA-256 hash is stored. Unredeemed licenses do not expire, but an operator can cancel them.
- The client redeems the code at `POST /licenses/redeem`. Redemption starts the term and binds the license to the submitted app and device identifier. A license allows one device.
- Terms are 1, 3, 6, or 12 calendar months, or lifetime. Month-end dates clamp to the last day in the target month. Lifetime licenses have no expiration.
- Clients validate online at first activation, then refresh about every 7 days. A signed Ed25519 token can authorize up to 14 offline days, capped by the license expiration. Cancellation takes effect on the next online validation; a device already offline can continue until its token expires.
- If the customer loses a code or replaces a device, operators cancel the old license and issue a replacement. Add a note to the replacement if you need to record the reason; replacement does not happen automatically.

## Routes

| Method | Route | Access | Purpose |
| --- | --- | --- | --- |
| `GET` | `/health` | Public | Liveness check |
| `GET`, `POST` | `/admin/apps` | Admin bearer token | List and create apps |
| `PATCH`, `DELETE` | `/admin/apps/{app_id}` | Admin bearer token | Update or delete an app; apps with licenses must be deactivated instead |
| `GET`, `POST` | `/admin/licenses` | Admin bearer token | List licenses and issue a new code |
| `POST` | `/admin/licenses/{license_id}/cancel` | Admin bearer token | Cancel a code or active license |
| `POST` | `/licenses/redeem` | App client | Redeem and bind a code to the first device |
| `POST` | `/licenses/validate` | App client | Validate online and obtain a signed offline entitlement |

Admin requests use `Authorization: Bearer <ADMIN_TOKEN>`. Keep the API behind HTTPS in production and protect the private signing key and database credentials.

Example issue request (admin token required):

```http
POST /admin/licenses
Authorization: Bearer <ADMIN_TOKEN>
Content-Type: application/json

{"app_id":"<app UUID>","term":"3_months","notes":"Manual sale reference"}
```

The response includes the generated `code` once. The app sends that code, its known `app_slug`, and a stable random `device_id` to `/licenses/redeem`; later checks use the same fields at `/licenses/validate`. Generate and persist the device identifier in the app's local data directory so restarts keep the same activation.
