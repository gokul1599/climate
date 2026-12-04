# STAGE 1.5 ENVIRONMENT AND SECRET AUDIT

## Environment-File Matrix
| File | Execution Mode | Tracked in Git? | Purpose |
| :--- | :--- | :---: | :--- |
| `.env` | Local Windows & WSL2 dev (`load_dotenv(".env")`) | **No** (`.gitignore`) | Holds local Neon DB & optional R2 credentials |
| `/etc/monsoonverse/worker.env` | Production `systemd` (`EnvironmentFile=`) | **No** (`chmod 600`, `*.env` in `.gitignore`) | Isolated production worker secrets owned by `monsoonverse:monsoonverse` |
| `.env.example` | Reference template | **Yes** (`!.env.example`) | Safe empty placeholders only (`MONSOONVERSE_S3_*`) |

## Security Verification
- `.gitignore` updated to ignore `worker.env` and `*.env` (except `.env.example`).
- Frontend bundle scan (`dashboard/dist/assets/*.js`): `SECRET_LEAKS_FOUND: 0`.
- Zero credentials printed in terminal output or any report.
