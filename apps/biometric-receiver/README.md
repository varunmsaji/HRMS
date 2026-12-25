# Biometric receiver

Accepts messages from biometric terminals on `POST /hdata.aspx` and stores them. It creates no
attendance, has no connection to the HRMS database, and runs as its own compose project.

**Not connected to production.** The protocol is not verified for the BioMax N-WL20, so the HRMS stack
deliberately has neither the network this service joins nor an nginx route to it. Both, and a certificate
for the host name, come with an approved rollout. Do not publish a port instead: terminals would then
send punches over plain HTTP.

```bash
uv sync
uv run ruff check . && uv run ruff format --check . && uv run mypy src && uv run pytest
```

To run it, copy `devices.example.json` to `devices.json` (never committed: it holds secrets), then
`docker compose up -d --build`. It fails until the network exists. To try it on your own machine, create
one first with `docker network create --internal hrms-prod_biometric`.

To see what has arrived, without user IDs or message bodies:

```bash
docker compose exec biometric-receiver python -m biometric_receiver.report
```
