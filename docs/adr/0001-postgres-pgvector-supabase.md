# ADR 0001: PostgreSQL with pgvector on a free Supabase project

- **Status:** accepted
- **Date:** 2026-12-02

## Context

The project must store passages with embeddings (vector search) and text (Portuguese
full-text search) and combine both in one query. The local Postgres on the development
machine is 17.5 without pgvector, and building the extension on Windows requires Visual
Studio. This is a personal project that must be demonstrable within two days.

## Decision

- PostgreSQL 17 with **pgvector** on a **free Supabase** project in a personal account,
  reached through a connection string (`DATABASE_URL`, Session pooler, São Paulo region).
- Vector and text search in the same database: `vector(1536)` and a generated `tsvector`
  in the `chunks` table.
- **Data API disabled.** The code connects to Postgres directly; exposing the tables over
  REST with the anonymous key brings no benefit and opens access without RLS.
- Default storage engine (heap), not OrioleDB.
- A `docker-compose.yml` with `pgvector/pgvector:pg17` for anyone reproducing locally.

## Alternatives considered

- **Dedicated vector database (Qdrant, Pinecone, Weaviate):** splits vectors and text into
  two systems and forces result fusion in the application. For a few thousand passages
  there is no scale gain to pay for it.
- **Local Postgres with pgvector built from source:** setup cost on Windows with no return
  within the deadline.
- **Local Docker as the main database:** viable, but the daemon was not running, and a hosted
  database makes the demo easier.
- **OrioleDB (beta on Supabase):** solves table bloat under heavy writes. The workload here
  is read-only, the choice is irreversible per project, and pgvector compatibility was not
  verified.

## Consequences

- Free Supabase projects pause after about 7 days without use: reactivate before a demo.
- The free plan's direct connection is IPv6-only; use the Session pooler (port 5432).
- The schema is idempotent (`python -m scripts.apply_schema`) and runs the same on Docker.

## Evidence

`apply_schema` on 2026-12-02: Postgres 17.12, pgvector 0.8.2, tables created.
