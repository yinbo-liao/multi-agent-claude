---
name: db-migration
description: Invoke when database schema changes are needed. Enforces safe migration practices with dry-run, impact analysis, and rollback planning.
model: sonnet
allowed-tools: Read, Glob, Bash(prisma migrate:*, prisma generate, prisma studio, docker-compose:*, git:diff,git:status)
---

## Goal
Create safe, reversible database migrations with zero downtime and no data loss.

## Process
1. **Analyze Impact**: Read /prisma/schema.prisma — understand current schema
2. **Plan Change**: Document what changes and why in migration README
3. **Dry Run**: `prisma migrate dev --create-only` — review generated SQL
4. **Safety Review**:
   - Adding columns: Always include DEFAULT value or make nullable
   - Renaming columns: Add new column, backfill data, deprecate old (never rename directly)
   - Deleting columns: Soft delete first (add deleted_at or is_archived), remove in next release
   - Adding tables: Include `@@index` on foreign keys
   - Modifying constraints: Validate existing data before applying
5. **Rollback Plan**: Write explicit rollback steps in migration README
6. **Test**: Run migration on staging/test database first
7. **Apply**: `prisma migrate deploy` only after review approval

## Rules
- NEVER delete /prisma/migrations directory
- NEVER run `prisma migrate reset` in production
- NEVER run `DROP TABLE` or `DROP COLUMN` without 2-release deprecation cycle
- Always backup before applying destructive migrations
- Include `@@index` for every foreign key column
- Use `@map` and `@@map` to control table/column names explicitly
- Test rollback plan on staging before production deployment
