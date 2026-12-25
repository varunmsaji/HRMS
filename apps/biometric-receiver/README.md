# Biometric receiver

Accepts messages from biometric terminals on `POST /hdata.aspx` and stores them. It creates no
attendance, has no connection to the HRMS database, and runs as its own compose project.

The protocol is **not verified** for the BioMax N-WL20. Design, limits and rollout:
[`hostinger-receiver-implementation.md`](../../docs/audits/biometric-integration/hostinger-receiver-implementation.md).

```bash
uv sync
uv run ruff check . && uv run ruff format --check . && uv run mypy src && uv run pytest
```

To run it, copy `devices.example.json` to `devices.json` (never committed: it holds secrets), then
`docker compose up -d --build`. The network it joins is created by the HRMS stack.

To see what has arrived, without user IDs or message bodies:

```bash
docker compose exec biometric-receiver python -m biometric_receiver.report
```
