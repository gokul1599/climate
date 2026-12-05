# MonsoonVerse Native Linux `systemd` Deployment

1. Create non-root service user & directories:
   ```bash
   sudo useradd --system --no-create-home --shell /usr/sbin/nologin monsoonverse
   sudo mkdir -p /etc/monsoonverse /var/lib/monsoonverse/object_store
   sudo chown -R monsoonverse:monsoonverse /var/lib/monsoonverse
   ```
2. Create secure environment file (`0600` permissions, owned by `monsoonverse:monsoonverse`), setting `DATABASE_URL` (least-privileged `monsoonverse_app` role) and the five Neon Object Storage variables (`AWS_ENDPOINT_URL_S3`, `AWS_REGION`, `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY`, `MONSOONVERSE_S3_BUCKET=monsoonverse-artifacts`):
   ```bash
   sudo install -o monsoonverse -g monsoonverse -m 600 /dev/null /etc/monsoonverse/worker.env
   # Populate DATABASE_URL, MONSOONVERSE_S3_BUCKET, AWS_ENDPOINT_URL_S3, AWS_REGION, AWS_ACCESS_KEY_ID, AWS_SECRET_ACCESS_KEY
   ```
3. Verify `journald` retention (`/etc/systemd/journald.conf` `SystemMaxUse=500M`) and `ecCodes` in the worker venv, then install & enable the timer (only with owner authorization):
   ```bash
   sudo cp deploy/systemd/monsoonverse-worker.service /etc/systemd/system/
   sudo cp deploy/systemd/monsoonverse-worker.timer /etc/systemd/system/
   sudo systemctl daemon-reload
   sudo systemctl enable --now monsoonverse-worker.timer
   systemctl status monsoonverse-worker.timer
   journalctl -u monsoonverse-worker.service -n 50 --no-pager
   ```
