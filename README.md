# Belagio Gatekeeper API

FastAPI service for manually issuing app licenses, activating one device per license, and validating access for Belagio desktop and mobile apps. Payments are handled outside this API.

## Run locally

Requirements: Python 3.11 or newer, `uv`, Docker Compose, and OpenSSL.

1. Copy `.env.example` to `.env`.
2. Set `ADMIN_TOKEN` to a long random value. Keep it private.
3. Generate an Ed25519 key with `openssl genpkey -algorithm Ed25519 -out license-signing-key.pem`, then export its public key with `openssl pkey -in license-signing-key.pem -pubout -out license-signing-public.pem`. Put the private PEM contents in `LICENSE_SIGNING_PRIVATE_KEY` as a quoted value with newlines written as `\n`. Keep the private key outside Git and the client apps; embed only the public key in each app to verify offline tokens.
4. Start PostgreSQL and prepare the environment:

   ```powershell
   docker compose up -d postgres
   uv sync
   uv run alembic upgrade head
   uv run uvicorn belagio_gatekeeper_api.main:app --reload
   ```

The API runs at `http://127.0.0.1:8000`; interactive documentation is at `/docs`.

## License lifecycle

- An operator creates an app under `/admin/apps` and issues a license under `/admin/licenses` using the admin bearer token.
- The issue response shows the plaintext code once. Only its SHA-256 hash is stored. Unredeemed licenses do not expire, but an operator can cancel them.
- The client redeems the code at `POST /licenses/redeem`. Redemption starts the term and binds the license to the submitted app and device identifier. A license allows one device.
- Terms are 1, 3, 6, or 12 calendar months, or lifetime. Month-end dates clamp to the last day in the target month. Lifetime licenses have no expiration.
- Clients validate online at first activation, then refresh about every 7 days. A signed Ed25519 token can authorize up to 14 offline days, capped by the license expiration. Cancellation takes effect on the next online validation; a device already offline can continue until its token expires.
- If the customer loses a code or replaces a device, operators cancel the old license and issue a replacement. `replacement_for_id` records the relation; it does not cancel the old license automatically.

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

