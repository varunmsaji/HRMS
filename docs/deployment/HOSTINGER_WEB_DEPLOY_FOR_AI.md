# Web deploys to the Hostinger VPS (superseded)

**Do not follow the old version of this page.** It described the server that production left on 2026-12-07:
a shared host where files were copied in by hand and built with `docker-compose.vps.yml`.

Release every change, web included, with [PRODUCTION_DEPLOYMENT.md](PRODUCTION_DEPLOYMENT.md), "Routine release".
The old procedure stays in this file's git history.

These rules still apply to the old server:

- It also runs **Hirico, a different app. Never touch it**: its containers, files, volumes and nginx site.
- Never delete files, images or volumes there, and never run `docker system prune` or `docker compose down -v`.
- Do not deploy HRMS to it. It is waiting to be retired.
