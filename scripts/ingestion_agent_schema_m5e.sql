-- M5-E: drop two unused columns on messages.
-- `answer_mode` (M4-F) belonged to the removed direct/search/research split (2026-11-26).
-- `tasks` (M4-W) belonged to the removed task checklist tool (tools/tasks.py).
-- Apply after M5-D.
-- statement
ALTER TABLE messages DROP COLUMN IF EXISTS answer_mode;
-- statement
ALTER TABLE messages DROP COLUMN IF EXISTS tasks;
