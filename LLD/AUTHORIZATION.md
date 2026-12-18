# Authorization and Isolation

## Central dependency

`get_workspace_access(firm_id, client_id)` resolves the authenticated bearer
identity, firm membership and workspace assignment in one place.

Rules:

- Owner/admin: firm membership grants workspace access.
- Accountant: firm membership plus explicit workspace assignment.
- Client: firm membership plus assignment to one client workspace.
- Missing firm membership: `404`, so an unrelated firm is not disclosed.
- Existing firm membership but missing workspace assignment: `403`.
- Workspace ID outside the firm: `404`.

## Query enforcement

Every document, extraction, chunk, chat, job and citation lookup includes both
`firm_id` and `client_id`. Composite foreign keys constrain extraction, chunk,
job and chat records to matching workspace rows. The authorization dependency
still runs on every route and must not be replaced by URL-only checks.

Signup:

- No invitation: creates a new firm and owner membership.
- Valid invitation: joins only the invited firm at the invitation role.
- Invitation email must match, replay is rejected and expiry is enforced.
