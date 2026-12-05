> English translation of [docs/api/00-接口目录/03-凭据.md](../../../../../docs/api/00-接口目录/03-凭据.md). The Chinese original is authoritative.

# Credentials

<!-- Generated from the API registration table (backend/api/src/app/endpoints.rs) by backend/api/src/api_tests/route_manifest.rs.  Do not modify manually:
     UPDATE_ROUTES=1 cargo test -p retainpdf-api --lib route_manifest -->

5 APIs. Belongs to the [API Directory](../00-API%20Index.md); see there for the possible values for "Who can use," "Responsible party," and "Currently used by." The prefix `/api/v1` is omitted from the addresses.

| Method | Address | Who can use | Responsible | Currently used by | Description | Old Address | Handler Function |
|---|---|---|---|---|---|---|---|
| GET | `/credentials` | admin | providers | web | List of credentials (without plaintext) |  | `credentials::list_credentials_route` |
| POST | `/credentials` | admin | providers | web | Create a new credential |  | `credentials::create_credential_route` |
| GET | `/credentials/:credential_ref` | admin | providers | web | A single credential (without plaintext) |  | `credentials::get_credential_route` |
| PUT | `/credentials/:credential_ref` | admin | providers | web | Update a credential |  | `credentials::update_credential_route` |
| DELETE | `/credentials/:credential_ref` | admin | providers | web | Delete a credential |  | `credentials::delete_credential_route` |