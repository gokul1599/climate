# MonsoonVerse Native Linux `systemd` Deployment

1. Create non-root service user & directories:
   ```bash
   sudo useradd --system --no-create-home --shell /usr/sbin/nologin monsoonverse
   sudo mkdir -p /etc/monsoonverse /var/lib/monsoonverse/object_store
   sudo chown -R monsoonverse:monsoonverse /var/lib/monsoonverse
   ```
2. Create secure environment file (`0600` permissions, owned by `monsoonverse:monsoonverse`), transferring `NEON_DATABASE_URL` from `.env` and the five Neon Object Storage variables (`AWS_ENDPOINT_URL_S3`, `AWS_REGION`, `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY`, `MONSOONVERSE_S3_BUCKET=monsoonverse-artifacts`) from `.env.neon-storage.local`:
   ```bash
   sudo cp .env /etc/monsoonverse/worker.env
   # Append AWS_ENDPOINT_URL_S3, AWS_REGION, AWS_ACCESS_KEY_ID, AWS_SECRET_ACCESS_KEY, MONSOONVERSE_S3_BUCKET
   sudo chown monsoonverse:monsoonverse /etc/monsoonverse/worker.env
   sudo chmod 600 /etc/monsoonverse/worker.env
   ```
3. Install & enable timer (only with owner authorization):
   ```bash
   sudo cp deploy/systemd/monsoonverse-worker.service /etc/systemd/system/
   sudo cp deploy/systemd/monsoonverse-worker.timer /etc/systemd/system/
   sudo systemctl daemon-reload
   sudo systemctl enable --now monsoonverse-worker.timer
   journalctl -u monsoonverse-worker.service -f
   ```
