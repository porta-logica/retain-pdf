> English translation of [docs/ops/planning/api-reorg/20261017-访问控制查登记表实现记录.md](../../../../../../docs/ops/planning/api-reorg/20261017-访问控制查登记表实现记录.md). The Chinese original is authoritative.

# Access Control: Retrieving Access Policies from the Registry

> Date: 2026-10-17
> Branch: `refactor/access-from-registry` (following `refactor/endpoint-registry`)
> Approach: Second branch of the [Interface Registry](20261017-interface-registry.md)

## What was done

In a multi-user environment, determining whether a website account can use a specific API endpoint was previously based on the `route_policy` within the `access.rs` account package, which used address prefixes for determination:
- `SIGNED_FAMILIES` listed the allowed prefixes.
- There were also several groups of prefixes that were restricted to administrators or completely disabled, along with specific exceptions.

Each entry in the interface registry now specifies who is allowed to use it. The previous branch included tests that verified this, confirming that 223 entries and the prefix-based checks were consistent. This iteration changes the implementation to directly query the registry:

- In `rust_api`, a new function `route_policy(method, route_template)` has been added to `app/endpoints.rs`.  The first time it's called, it populates a lookup table from the entire registry:
    - If both the method and address are registered, the policy from the registry is used.
    - If only the address is registered, the most restrictive policy among all methods for that address is used.
    - If neither the method nor the address is registered, the access is denied (closed).
- The `enforce_access` middleware retrieves the policy and passes it to the account package's `authorize_route(principal, policy, template, params)`.
- The account package only handles "how to execute the policy" and "ownership of path parameters," and no longer needs to guess which category an address belongs to.
- The `route_policy`, `SIGNED_FAMILIES`, and prefix-specific exceptions within the account package have been removed.

## Has this made things stricter or more lenient?

- The 223 entries in the registry produce the same results as the previous prefix-based checks, and these were individually verified in the previous branch's tests.
- For requests with an incorrect method (correct address, incorrect method):
    - axum will return a 405 error. However, the access control middleware is attached to the route and will be executed first.
    - If the policy is "deny if not registered," website accounts would receive a 404 instead of a 405.
    - Therefore, in this scenario, the most restrictive policy for that address and method is used.  Previously, when using address prefixes, different methods for the same address would have the same policy, so the result is the same as before.
- Requests with unregistered addresses will not reach this point: axum will not match the route, so the route's middleware will not be executed, and a 404 will be returned directly.
- The unit tests for the policy logic that were previously in the account package have been moved to `api_tests/route_manifest.rs` in `rust_api`. The test cases and expected results have not been changed and now run against the registry.
- Two additional test cases have been added for requests with incorrect methods: `DELETE /api/v1/jobs` is now configured to require login (returning 405), and `GET /api/v1/fonts/upload` is configured to be accessible only to administrators.

## Testing

- `route_policies_come_from_the_registry`:  Tests that were migrated from the previous implementation.
- `route_manifest_matches_snapshot`: The "who can use" column in the interface manifest is now directly derived from the registry. The `docs/routes.txt` file has not been changed.
- Multi-user isolation, admin panel, and account testing continue to pass as expected.

## Next Steps

This completes step 8.  Remaining tasks include:
- After the frontend is updated to read from `/files`, update the old links in the product manifest.
- Remove old addresses based on access statistics.
- Update the old address descriptions in the contract files.