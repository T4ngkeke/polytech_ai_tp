-- M5-D additive: course slide pages the model chose to display below an answer
-- (show_page tool: [{document_id, revision_id, filename, page_no, caption}]). Apply after M5-C.
-- statement
ALTER TABLE messages ADD COLUMN IF NOT EXISTS shown_pages JSON;
