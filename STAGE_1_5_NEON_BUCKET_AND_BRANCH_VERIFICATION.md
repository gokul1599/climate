# STAGE 1.5 NEON BUCKET AND BRANCH VERIFICATION

## Neon CLI & Auth Check
- Installed official `neon` CLI (`9.10.0`).
- `neon config status` returned: `ERROR: Not signed in: profile "DEFAULT" has no stored credential, and this shell has no terminal to start a browser sign-in from.`
- `NEON_API_KEY`: `False` (unset in `.env`, Windows env, and WSL2 env).

## Verification Status
- **PostgreSQL Project Host (non-sensitive):** `ep-proud-sun-biqngtnp-pooler.c-5.ap-southeast-1.aws.neon.tech` (`aws-ap-southeast-1`, Singapore).
- **Bucket `monsoonverse-artifacts` & Active Branch Storage State (`GET /projects/{id}/branches/{branch_id}/storage`):** **BLOCKED / NOT VERIFIED** — requires owner `neon login` or `NEON_API_KEY` / branch storage credentials.
