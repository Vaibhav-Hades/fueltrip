# ADR 0002: Ephemeral in-memory route store

Status: accepted (2026-12-15)

**Context.** `/fuel/estimate` and `/pumps/near-route` must use the router's road-network distance and geometry,
and the client must not be able to substitute a straight-line distance. Persisting routes would create
trip-history records, which the privacy rules forbid.

**Decision.** `POST /trips/route` stores the computed route in an in-process TTL cache (30 min, bounded size) and
returns a random `route_id`. Follow-up calls reference the id. Routes are never written to the database or logs.
Expired ids return `route_expired_or_unknown`; the web app transparently re-routes.

**Consequences.** Multi-instance production hosting needs a shared short-TTL cache (e.g. Redis) or sticky
routing — part of D8.
