"""Add evidence-based bulk ranking workflow."""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql


revision = "20260723_0002"
down_revision = "20260718_0001"
branch_labels = None
depends_on = None


def _columns(table: str) -> set[str]:
    return {item["name"] for item in sa.inspect(op.get_bind()).get_columns(table)}


def upgrade() -> None:
    inspector = sa.inspect(op.get_bind())
    tables = set(inspector.get_table_names())

    if "job_versions" not in tables:
        op.create_table(
            "job_versions",
            sa.Column("organization_id", postgresql.UUID(as_uuid=True), nullable=False),
            sa.Column("job_id", postgresql.UUID(as_uuid=True), nullable=False),
            sa.Column("version", sa.Integer(), nullable=False),
            sa.Column("title", sa.String(length=180), nullable=False),
            sa.Column("description", sa.Text(), nullable=False),
            sa.Column("criteria", postgresql.JSONB(), nullable=False),
            sa.Column("criteria_hash", sa.String(length=64), nullable=False),
            sa.Column("approved_by_id", postgresql.UUID(as_uuid=True), nullable=True),
            sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
            sa.ForeignKeyConstraint(["approved_by_id"], ["users.id"], ondelete="SET NULL"),
            sa.ForeignKeyConstraint(["job_id"], ["jobs.id"], ondelete="CASCADE"),
            sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"], ondelete="CASCADE"),
            sa.PrimaryKeyConstraint("id"),
            sa.UniqueConstraint("job_id", "version"),
        )
        op.create_index("ix_job_versions_job_id", "job_versions", ["job_id"])
        op.create_index("ix_job_versions_organization_id", "job_versions", ["organization_id"])
        op.create_index("ix_job_versions_criteria_hash", "job_versions", ["criteria_hash"])

    candidate_columns = _columns("candidates")
    if "email" in candidate_columns:
        op.alter_column("candidates", "email", existing_type=sa.String(length=320), nullable=True)

    document_columns = _columns("candidate_documents")
    for name, column in [
        ("pages", sa.Column("pages", postgresql.JSONB(), nullable=False, server_default="[]")),
        ("parser", sa.Column("parser", sa.String(length=80), nullable=False, server_default="")),
        (
            "malware_scan_status",
            sa.Column(
                "malware_scan_status",
                sa.String(length=30),
                nullable=False,
                server_default="pending",
            ),
        ),
    ]:
        if name not in document_columns:
            op.add_column("candidate_documents", column)
    if "malware_scan_status" not in document_columns:
        op.create_index(
            "ix_candidate_documents_malware_scan_status",
            "candidate_documents",
            ["malware_scan_status"],
        )

    application_columns = _columns("applications")
    for name, column in [
        (
            "ranking_status",
            sa.Column(
                "ranking_status", sa.String(length=30), nullable=False, server_default="not_ranked"
            ),
        ),
        (
            "required_gaps",
            sa.Column("required_gaps", postgresql.JSONB(), nullable=False, server_default="[]"),
        ),
        (
            "ranking_confidence",
            sa.Column(
                "ranking_confidence", sa.String(length=20), nullable=False, server_default=""
            ),
        ),
    ]:
        if name not in application_columns:
            op.add_column("applications", column)
    if "ranking_status" not in application_columns:
        op.create_index("ix_applications_ranking_status", "applications", ["ranking_status"])

    ranking_columns = _columns("ranking_runs")
    ranking_additions = [
        (
            "document_id",
            sa.Column("document_id", postgresql.UUID(as_uuid=True), nullable=True),
        ),
        (
            "job_version_id",
            sa.Column("job_version_id", postgresql.UUID(as_uuid=True), nullable=True),
        ),
        (
            "status",
            sa.Column("status", sa.String(length=30), nullable=False, server_default="completed"),
        ),
        ("error", sa.Column("error", sa.Text(), nullable=False, server_default="")),
        (
            "criteria_hash",
            sa.Column("criteria_hash", sa.String(length=64), nullable=False, server_default=""),
        ),
        (
            "scoring_method",
            sa.Column(
                "scoring_method",
                sa.String(length=80),
                nullable=False,
                server_default="weighted-criteria-v2",
            ),
        ),
        (
            "fallback_used",
            sa.Column("fallback_used", sa.Boolean(), nullable=False, server_default=sa.false()),
        ),
    ]
    for name, column in ranking_additions:
        if name not in ranking_columns:
            op.add_column("ranking_runs", column)
    if "document_id" not in ranking_columns:
        op.create_foreign_key(
            "fk_ranking_runs_document_id",
            "ranking_runs",
            "candidate_documents",
            ["document_id"],
            ["id"],
            ondelete="SET NULL",
        )
        op.create_index("ix_ranking_runs_document_id", "ranking_runs", ["document_id"])
    if "job_version_id" not in ranking_columns:
        op.create_foreign_key(
            "fk_ranking_runs_job_version_id",
            "ranking_runs",
            "job_versions",
            ["job_version_id"],
            ["id"],
            ondelete="SET NULL",
        )
        op.create_index("ix_ranking_runs_job_version_id", "ranking_runs", ["job_version_id"])
    if "status" not in ranking_columns:
        op.create_index("ix_ranking_runs_status", "ranking_runs", ["status"])

    tables = set(sa.inspect(op.get_bind()).get_table_names())
    if "cv_batches" not in tables:
        op.create_table(
            "cv_batches",
            sa.Column("organization_id", postgresql.UUID(as_uuid=True), nullable=False),
            sa.Column("job_id", postgresql.UUID(as_uuid=True), nullable=False),
            sa.Column("uploaded_by_id", postgresql.UUID(as_uuid=True), nullable=True),
            sa.Column("status", sa.String(length=30), nullable=False),
            sa.Column("total_files", sa.Integer(), nullable=False),
            sa.Column("completed_files", sa.Integer(), nullable=False),
            sa.Column("failed_files", sa.Integer(), nullable=False),
            sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
            sa.ForeignKeyConstraint(["job_id"], ["jobs.id"], ondelete="CASCADE"),
            sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"], ondelete="CASCADE"),
            sa.ForeignKeyConstraint(["uploaded_by_id"], ["users.id"], ondelete="SET NULL"),
            sa.PrimaryKeyConstraint("id"),
        )
        op.create_index("ix_cv_batches_job_id", "cv_batches", ["job_id"])
        op.create_index("ix_cv_batches_organization_id", "cv_batches", ["organization_id"])
        op.create_index("ix_cv_batches_status", "cv_batches", ["status"])

    tables = set(sa.inspect(op.get_bind()).get_table_names())
    if "cv_batch_items" not in tables:
        op.create_table(
            "cv_batch_items",
            sa.Column("batch_id", postgresql.UUID(as_uuid=True), nullable=False),
            sa.Column("application_id", postgresql.UUID(as_uuid=True), nullable=True),
            sa.Column("document_id", postgresql.UUID(as_uuid=True), nullable=True),
            sa.Column("filename", sa.String(length=255), nullable=False),
            sa.Column("status", sa.String(length=30), nullable=False),
            sa.Column("error", sa.Text(), nullable=False),
            sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
            sa.ForeignKeyConstraint(["application_id"], ["applications.id"], ondelete="SET NULL"),
            sa.ForeignKeyConstraint(["batch_id"], ["cv_batches.id"], ondelete="CASCADE"),
            sa.ForeignKeyConstraint(
                ["document_id"], ["candidate_documents.id"], ondelete="SET NULL"
            ),
            sa.PrimaryKeyConstraint("id"),
        )
        op.create_index("ix_cv_batch_items_batch_id", "cv_batch_items", ["batch_id"])
        op.create_index("ix_cv_batch_items_application_id", "cv_batch_items", ["application_id"])
        op.create_index("ix_cv_batch_items_document_id", "cv_batch_items", ["document_id"])
        op.create_index("ix_cv_batch_items_status", "cv_batch_items", ["status"])


def downgrade() -> None:
    op.drop_table("cv_batch_items")
    op.drop_table("cv_batches")
    for column in [
        "fallback_used",
        "scoring_method",
        "criteria_hash",
        "error",
        "status",
        "job_version_id",
        "document_id",
    ]:
        op.drop_column("ranking_runs", column)
    for column in ["ranking_confidence", "required_gaps", "ranking_status"]:
        op.drop_column("applications", column)
    for column in ["malware_scan_status", "parser", "pages"]:
        op.drop_column("candidate_documents", column)
    op.alter_column("candidates", "email", existing_type=sa.String(length=320), nullable=False)
    op.drop_table("job_versions")
