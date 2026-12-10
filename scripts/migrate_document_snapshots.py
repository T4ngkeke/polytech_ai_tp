"""Explicit PostgreSQL schema migration; defaults to read-only dry-run.

Usage: python -m scripts.migrate_document_snapshots --database-url URL [--apply]
Never selects the application's database implicitly. Downgrade deletes nothing:
roll back an uncommitted transaction, or disable feature flags after deployment.
"""
import argparse
import asyncio
import hashlib
from pathlib import Path
from sqlalchemy import text
from sqlalchemy.ext.asyncio import create_async_engine

VERSION = 'm1_document_snapshots_v1'
SQL_PATH = Path(__file__).with_name('ingestion_agent_schema.sql')
# Each delivered file keeps its own version and checksum. A later change is a
# new file appended here, never an edit of a file that may already be applied.
M2_VERSION = 'm2_structured_ingest_v1'
M2_SQL_PATH = Path(__file__).with_name('ingestion_agent_schema_m2.sql')
M2C_VERSION = 'm2c_structured_review_v1'
M2C_SQL_PATH = Path(__file__).with_name('ingestion_agent_schema_m2c.sql')
M3A_VERSION = 'm3a_pdf_parse_v1'
M3A_SQL_PATH = Path(__file__).with_name('ingestion_agent_schema_m3a.sql')
M3B_VERSION = 'm3b_pdf_index_v1'
M3B_SQL_PATH = Path(__file__).with_name('ingestion_agent_schema_m3b.sql')
M4C_VERSION = 'm4c_research_persistence_v1'
M4C_SQL_PATH = Path(__file__).with_name('ingestion_agent_schema_m4c.sql')
M4E_VERSION = 'm4e_clarification_v1'
M4E_SQL_PATH = Path(__file__).with_name('ingestion_agent_schema_m4e.sql')
M4F_VERSION = 'm4f_answer_modes_v1'
M4F_SQL_PATH = Path(__file__).with_name('ingestion_agent_schema_m4f.sql')
M4G_VERSION = 'm4g_picture_captions_v1'
M4G_SQL_PATH = Path(__file__).with_name('ingestion_agent_schema_m4g.sql')
M4H_VERSION = 'm4h_job_not_before_v1'
M4H_SQL_PATH = Path(__file__).with_name('ingestion_agent_schema_m4h.sql')
M4I_VERSION = 'm4i_quota_week_v1'
M4I_SQL_PATH = Path(__file__).with_name('ingestion_agent_schema_m4i.sql')
M4J_VERSION = 'm4j_rule_items_v1'
M4J_SQL_PATH = Path(__file__).with_name('ingestion_agent_schema_m4j.sql')
M4K_VERSION = 'm4k_exam_files_v1'
M4K_SQL_PATH = Path(__file__).with_name('ingestion_agent_schema_m4k.sql')
M4L_VERSION = 'm4l_tour_v1'
M4L_SQL_PATH = Path(__file__).with_name('ingestion_agent_schema_m4l.sql')
M4M_VERSION = 'm4m_rule_source_v1'
M4M_SQL_PATH = Path(__file__).with_name('ingestion_agent_schema_m4m.sql')
M4N_VERSION = 'm4n_reset_outcome_v1'
M4N_SQL_PATH = Path(__file__).with_name('ingestion_agent_schema_m4n.sql')
M4O_VERSION = 'm4o_must_change_password_v1'
M4O_SQL_PATH = Path(__file__).with_name('ingestion_agent_schema_m4o.sql')
M4P_VERSION = 'm4p_features_v1'
M4P_SQL_PATH = Path(__file__).with_name('ingestion_agent_schema_m4p.sql')
M4Q_VERSION = 'm4q_notifications_v1'
M4Q_SQL_PATH = Path(__file__).with_name('ingestion_agent_schema_m4q.sql')
M4R_VERSION = 'm4r_user_settings_v1'
M4R_SQL_PATH = Path(__file__).with_name('ingestion_agent_schema_m4r.sql')
M4S_VERSION = 'm4s_chat_files_v1'
M4S_SQL_PATH = Path(__file__).with_name('ingestion_agent_schema_m4s.sql')
M4T_VERSION = 'm4t_message_versions_v1'
M4T_SQL_PATH = Path(__file__).with_name('ingestion_agent_schema_m4t.sql')
M4U_VERSION = 'm4u_student_memories_v1'
M4U_SQL_PATH = Path(__file__).with_name('ingestion_agent_schema_m4u.sql')
M4V_VERSION = 'm4v_course_use_v1'
M4V_SQL_PATH = Path(__file__).with_name('ingestion_agent_schema_m4v.sql')
M4W_VERSION = 'm4w_task_checklist_v1'
M4W_SQL_PATH = Path(__file__).with_name('ingestion_agent_schema_m4w.sql')
M4X_VERSION = 'm4x_web_sources_v1'
M4X_SQL_PATH = Path(__file__).with_name('ingestion_agent_schema_m4x.sql')
M4Y_VERSION = 'm4y_code_runs_v1'
M4Y_SQL_PATH = Path(__file__).with_name('ingestion_agent_schema_m4y.sql')
M4Z_VERSION = 'm4z_follow_ups_v1'
M4Z_SQL_PATH = Path(__file__).with_name('ingestion_agent_schema_m4z.sql')
M5A_VERSION = 'm5a_context_summary_v1'
M5A_SQL_PATH = Path(__file__).with_name('ingestion_agent_schema_m5a.sql')
M5B_VERSION = 'm5b_drop_unused_tables_v1'
M5B_SQL_PATH = Path(__file__).with_name('ingestion_agent_schema_m5b.sql')
M5C_VERSION = 'm5c_exam_mode_since_v1'
M5C_SQL_PATH = Path(__file__).with_name('ingestion_agent_schema_m5c.sql')
M5D_VERSION = 'm5d_shown_pages_v1'
M5D_SQL_PATH = Path(__file__).with_name('ingestion_agent_schema_m5d.sql')
M5E_VERSION = 'm5e_drop_unused_message_columns_v1'
M5E_SQL_PATH = Path(__file__).with_name('ingestion_agent_schema_m5e.sql')
M5F_VERSION = 'm5f_exam_features_v1'
M5F_SQL_PATH = Path(__file__).with_name('ingestion_agent_schema_m5f.sql')
MIGRATIONS = ((VERSION, SQL_PATH), (M2_VERSION, M2_SQL_PATH), (M2C_VERSION, M2C_SQL_PATH),
              (M3A_VERSION, M3A_SQL_PATH), (M3B_VERSION, M3B_SQL_PATH),
              (M4C_VERSION, M4C_SQL_PATH), (M4E_VERSION, M4E_SQL_PATH),
              (M4F_VERSION, M4F_SQL_PATH), (M4G_VERSION, M4G_SQL_PATH),
              (M4H_VERSION, M4H_SQL_PATH), (M4I_VERSION, M4I_SQL_PATH),
              (M4J_VERSION, M4J_SQL_PATH),
              (M4K_VERSION, M4K_SQL_PATH),
              (M4L_VERSION, M4L_SQL_PATH),
              (M4M_VERSION, M4M_SQL_PATH),
              (M4N_VERSION, M4N_SQL_PATH),
              (M4O_VERSION, M4O_SQL_PATH),
              (M4P_VERSION, M4P_SQL_PATH),
              (M4Q_VERSION, M4Q_SQL_PATH),
              (M4R_VERSION, M4R_SQL_PATH),
              (M4S_VERSION, M4S_SQL_PATH),
              (M4T_VERSION, M4T_SQL_PATH),
              (M4U_VERSION, M4U_SQL_PATH),
              (M4V_VERSION, M4V_SQL_PATH),
              (M4W_VERSION, M4W_SQL_PATH),
              (M4X_VERSION, M4X_SQL_PATH),
              (M4Y_VERSION, M4Y_SQL_PATH),
              (M4Z_VERSION, M4Z_SQL_PATH),
              (M5A_VERSION, M5A_SQL_PATH),
              (M5B_VERSION, M5B_SQL_PATH),
              (M5C_VERSION, M5C_SQL_PATH),
              (M5D_VERSION, M5D_SQL_PATH),
              (M5E_VERSION, M5E_SQL_PATH),
              (M5F_VERSION, M5F_SQL_PATH))

# Run before a version's own statements, only when it is applied. M4-J copies
# the old `rules` table, which a new database no longer has (its model went on
# 2026-11-26): an empty one lets M4-J run, and M5-B drops it again.
BEFORE = {M4J_VERSION: ('CREATE TABLE IF NOT EXISTS rules (id UUID PRIMARY KEY, level TEXT NOT NULL, '
                        'target_id UUID NOT NULL, rules_text TEXT NOT NULL, '
                        'is_active BOOLEAN NOT NULL DEFAULT true)',)}


async def _apply_one(conn, version, path):
    sql = path.read_text()
    checksum = hashlib.sha256(sql.encode()).hexdigest()
    previous = await conn.scalar(text('SELECT checksum FROM document_schema_migrations WHERE version=:version'), {'version': version})
    if previous:
        if previous != checksum:
            raise ValueError('migration_checksum_mismatch')
        return False
    for stmt in BEFORE.get(version, ()):
        await conn.execute(text(stmt))
    for stmt in sql.split('-- statement')[1:]:
        if stmt.strip():
            await conn.execute(text(stmt))
    await conn.execute(text('INSERT INTO document_schema_migrations(version,checksum) VALUES (:version,:checksum)'),
                       {'version': version, 'checksum': checksum})
    return True


async def apply_migration(conn):
    """Apply every pending version in order, in the caller's one transaction."""
    if conn.dialect.name != 'postgresql':
        raise ValueError('M1 migration requires PostgreSQL')
    # Serialize even first application (before the ledger exists).
    await conn.execute(text("SELECT pg_advisory_xact_lock(719202601)"))
    await conn.execute(text('CREATE TABLE IF NOT EXISTS document_schema_migrations '
                           '(version TEXT PRIMARY KEY, checksum TEXT NOT NULL, applied_at TIMESTAMPTZ NOT NULL DEFAULT now())'))
    applied = [await _apply_one(conn, version, path) for version, path in MIGRATIONS]
    return 'applied' if any(applied) else 'already_applied'


async def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--database-url', required=True)
    parser.add_argument('--apply', action='store_true')
    args = parser.parse_args()
    engine = create_async_engine(args.database_url)
    try:
        async with engine.begin() as conn:
            if args.apply:
                print(await apply_migration(conn))
            else:
                if conn.dialect.name != 'postgresql':
                    raise ValueError('M1 migration requires PostgreSQL')
                exists = await conn.scalar(text("SELECT to_regclass('public.documents') IS NOT NULL"))
                print({'mode': 'dry-run', 'versions': [version for version, _ in MIGRATIONS],
                       'legacy_documents_table': exists, 'new_tables': 14,
                       'content_migration': False, 'destructive_down': False})
    finally:
        await engine.dispose()


if __name__ == '__main__':
    asyncio.run(main())
