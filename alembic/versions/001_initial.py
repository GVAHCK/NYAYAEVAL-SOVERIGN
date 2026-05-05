"""Initial database migration: all 7 tables + enums + triggers + indexes."""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "001_initial"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    """Create all tables, enums, functions, and triggers."""

    # ── Enum Types ──────────────────────────────────────────
    tender_status = postgresql.ENUM(
        "UPLOADED", "PROCESSING", "READY", "EVALUATING", "COMPLETE",
        name="tender_status", create_type=True,
    )
    criterion_type = postgresql.ENUM(
        "NUMERIC_GTE", "NUMERIC_LTE", "NUMERIC_RANGE", "BOOLEAN",
        "DATE_AFTER", "DATE_WITHIN", "CATEGORICAL", "TEXT_PRESENCE",
        name="criterion_type", create_type=True,
    )
    org_type = postgresql.ENUM(
        "GENERAL", "MSE", "STARTUP", "WOMEN_SHG",
        name="org_type", create_type=True,
    )
    doc_type = postgresql.ENUM(
        "FINANCIAL", "CERT", "EXPERIENCE", "LEGAL", "OTHER",
        name="doc_type", create_type=True,
    )
    document_status = postgresql.ENUM(
        "UPLOADED", "SCANNING", "OCR_PROCESSING", "PROCESSED", "FAILED",
        name="document_status", create_type=True,
    )
    verdict_type = postgresql.ENUM(
        "ELIGIBLE", "NOT_ELIGIBLE", "NEEDS_REVIEW", "EXEMPT",
        name="verdict_type", create_type=True,
    )
    routing_action = postgresql.ENUM(
        "AUTO_COMMIT", "HUMAN_REVIEW", "RESCAN_REQUEST", "AUTO_REJECT",
        name="routing_action", create_type=True,
    )
    review_action_type = postgresql.ENUM(
        "APPROVED", "OVERRIDDEN", "REJECTED",
        name="review_action_type", create_type=True,
    )

    # Create all enum types
    for enum_type in [
        tender_status, criterion_type, org_type, doc_type,
        document_status, verdict_type, routing_action, review_action_type,
    ]:
        enum_type.create(op.get_bind(), checkfirst=True)

    # ── Table: tenders ──────────────────────────────────────
    op.create_table(
        "tenders",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("name", sa.String(500), nullable=False),
        sa.Column("reference_number", sa.String(100), nullable=False, unique=True),
        sa.Column("department", sa.String(300), nullable=False),
        sa.Column("upload_ts", sa.DateTime(timezone=True), nullable=False),
        sa.Column("encrypted_path", sa.String(1000), nullable=False),
        sa.Column("status", tender_status, nullable=False, server_default="UPLOADED"),
        sa.Column("officer_id", sa.String(100), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )
    op.create_index("ix_tenders_status", "tenders", ["status"])
    op.create_index("ix_tenders_officer_id", "tenders", ["officer_id"])

    # ── Table: criteria ─────────────────────────────────────
    op.create_table(
        "criteria",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("tender_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("tenders.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("text", sa.Text, nullable=False),
        sa.Column("type", criterion_type, nullable=False),
        sa.Column("comparator", sa.String(50), nullable=True),
        sa.Column("threshold_value", sa.Float, nullable=True),
        sa.Column("threshold_unit", sa.String(50), nullable=True),
        sa.Column("mandatory", sa.Boolean, nullable=False, server_default="true"),
        sa.Column("source_page", sa.Integer, nullable=True),
        sa.Column("source_bbox", postgresql.JSONB, nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )
    op.create_index("ix_criteria_tender_id", "criteria", ["tender_id"])

    # ── Table: bidders ──────────────────────────────────────
    op.create_table(
        "bidders",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("tender_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("tenders.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("name", sa.String(500), nullable=False),
        sa.Column("registration_number", sa.String(100), nullable=True),
        sa.Column("org_type", org_type, nullable=False, server_default="GENERAL"),
        sa.Column("dpiit_cert_number", sa.String(100), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )
    op.create_index("ix_bidders_tender_id", "bidders", ["tender_id"])

    # ── Table: bidder_documents ─────────────────────────────
    op.create_table(
        "bidder_documents",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("bidder_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("bidders.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("file_path", sa.String(1000), nullable=False),
        sa.Column("original_filename", sa.String(500), nullable=False),
        sa.Column("doc_type", doc_type, nullable=False, server_default="OTHER"),
        sa.Column("ocr_quality", sa.Float, nullable=True),
        sa.Column("ocr_text_path", sa.String(1000), nullable=True),
        sa.Column("status", document_status, nullable=False, server_default="UPLOADED"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )
    op.create_index("ix_bidder_documents_bidder_id", "bidder_documents", ["bidder_id"])

    # ── Table: extractions ──────────────────────────────────
    op.create_table(
        "extractions",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("doc_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("bidder_documents.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("criterion_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("criteria.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("raw_value", sa.Text, nullable=True),
        sa.Column("normalized_value", sa.Float, nullable=True),
        sa.Column("confidence_l1", sa.Float, nullable=False, server_default="0.0"),
        sa.Column("confidence_l2", sa.Float, nullable=False, server_default="0.0"),
        sa.Column("confidence_l3", sa.Float, nullable=False, server_default="0.0"),
        sa.Column("bbox_page", sa.Integer, nullable=True),
        sa.Column("bbox_coords", postgresql.JSONB, nullable=True),
        sa.Column("extracted_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )
    op.create_index("ix_extractions_doc_id", "extractions", ["doc_id"])
    op.create_index("ix_extractions_criterion_id", "extractions", ["criterion_id"])

    # ── Table: decisions ────────────────────────────────────
    op.create_table(
        "decisions",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("tender_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("tenders.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("bidder_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("bidders.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("criterion_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("criteria.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("verdict", verdict_type, nullable=False),
        sa.Column("rule_applied", sa.String(50), nullable=True),
        sa.Column("policy_applied", sa.String(100), nullable=True),
        sa.Column("effective_threshold", sa.Float, nullable=True),
        sa.Column("fraud_score", sa.Float, nullable=False, server_default="0.0"),
        sa.Column("routing", routing_action, nullable=False),
        sa.Column("reviewed_by", sa.String(100), nullable=True),
        sa.Column("review_action", review_action_type, nullable=True),
        sa.Column("review_justification", sa.Text, nullable=True),
        sa.Column("reviewed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )
    op.create_index("ix_decisions_tender_id", "decisions", ["tender_id"])
    op.create_index("ix_decisions_bidder_id", "decisions", ["bidder_id"])
    op.create_index("ix_decisions_criterion_id", "decisions", ["criterion_id"])
    # Partial index for review queue
    op.create_index(
        "ix_decisions_review_queue",
        "decisions",
        ["routing", "reviewed_by"],
        postgresql_where=sa.text("routing = 'HUMAN_REVIEW' AND reviewed_by IS NULL"),
    )

    # ── Table: audit_log (IMMUTABLE) ────────────────────────
    op.create_table(
        "audit_log",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("entity_type", sa.String(100), nullable=False),
        sa.Column("entity_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("actor_id", sa.String(100), nullable=False),
        sa.Column("event", sa.String(50), nullable=False),
        sa.Column("prev_state", postgresql.JSONB, nullable=True),
        sa.Column("new_state", postgresql.JSONB, nullable=True),
        sa.Column("justification", sa.Text, nullable=False, server_default=""),
        sa.Column("sha256", sa.String(64), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        # NO updated_at — this table is immutable
    )
    op.create_index("ix_audit_log_entity_id", "audit_log", ["entity_id"])
    op.create_index("ix_audit_log_event", "audit_log", ["event"])

    # ── Immutability Trigger ────────────────────────────────
    op.execute("""
        CREATE OR REPLACE FUNCTION raise_immutable()
        RETURNS TRIGGER AS $$
        BEGIN
            RAISE EXCEPTION 'audit_log is immutable: UPDATE and DELETE operations are prohibited';
            RETURN NULL;
        END;
        $$ LANGUAGE plpgsql;
    """)

    op.execute("""
        CREATE TRIGGER audit_immutable
        BEFORE UPDATE OR DELETE ON audit_log
        FOR EACH ROW
        EXECUTE FUNCTION raise_immutable();
    """)


def downgrade() -> None:
    """Drop all tables and types."""
    op.execute("DROP TRIGGER IF EXISTS audit_immutable ON audit_log")
    op.execute("DROP FUNCTION IF EXISTS raise_immutable()")

    op.drop_table("audit_log")
    op.drop_table("decisions")
    op.drop_table("extractions")
    op.drop_table("bidder_documents")
    op.drop_table("bidders")
    op.drop_table("criteria")
    op.drop_table("tenders")

    for enum_name in [
        "review_action_type", "routing_action", "verdict_type",
        "document_status", "doc_type", "org_type",
        "criterion_type", "tender_status",
    ]:
        op.execute(f"DROP TYPE IF EXISTS {enum_name}")
