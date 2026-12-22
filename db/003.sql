-- Existing questions have no trusted revision and must expire silently.
ALTER TABLE conversations ADD COLUMN IF NOT EXISTS due_revision bigint;
