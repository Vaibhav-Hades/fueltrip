# ADR 0001: Local infrastructure without Docker on the development machine

Status: accepted (2026-12-15) · Relates to: v0.4 §16 condition "local Docker infrastructure only"

**Context.** Docker Desktop and WSL are not installed on the development machine (checked 2026-12-15) and
installing them needs administrator rights and licence acceptance by the owner.

**Decision.** Keep the approved architecture and run the same components natively and locally:
PostgreSQL 17.7 + PostGIS 3.7 from the official EDB/OSGeo Windows binary zips under `.tools/` (port 55432),
Valhalla 3.9.3 from the `pyvalhalla` wheel (which ships `valhalla_build_tiles` and `valhalla_service`), and
pyosmium instead of the `osmium` CLI. `infra/docker-compose.yml` and Dockerfiles are provided for machines with
Docker; nothing in the code depends on how the services are started.

**Consequences.** Still local-only and free; no cloud resources. CI uses the `postgis/postgis` service container.
The architecture decision register is unchanged.
