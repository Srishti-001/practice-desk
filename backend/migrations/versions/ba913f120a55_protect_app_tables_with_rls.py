"""Keep app data behind the backend when deployed on Supabase.

Revision ID: ba913f120a55
Revises: afdad2900274
"""
from alembic import op

revision = 'ba913f120a55'
down_revision = 'afdad2900274'
branch_labels = None
depends_on = None

TABLES = ('users', 'firms', 'memberships', 'firm_invitations', 'client_workspaces',
          'workspace_assignments', 'documents', 'extractions', 'document_chunks',
          'chat_messages', 'processing_jobs')

def upgrade():
    if op.get_bind().dialect.name == 'postgresql':
        for table in TABLES:
            op.execute(f'ALTER TABLE "{table}" ENABLE ROW LEVEL SECURITY')

def downgrade():
    if op.get_bind().dialect.name == 'postgresql':
        for table in TABLES:
            op.execute(f'ALTER TABLE "{table}" DISABLE ROW LEVEL SECURITY')
