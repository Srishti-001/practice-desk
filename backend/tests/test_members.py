from sqlalchemy import text
import pytest

from test_authz import sign_up, auth, create_workspace, _add_member


def test_member_management_roles_and_immediate_revocation(client):
    owner, owner_id, firm = sign_up(client, 'members-owner@example.com', 'Members')
    workspace = create_workspace(client, owner, firm, 'Client')
    accountant = _add_member(client, owner, firm, 'members-accountant@example.com', 'accountant')
    admin = _add_member(client, owner, firm, 'members-admin@example.com', 'admin')
    accountant_id = client.get('/auth/me', headers=auth(accountant)).json()['id']
    admin_id = client.get('/auth/me', headers=auth(admin)).json()['id']
    base = f'/firms/{firm}'
    assert client.get(base + '/members', headers=auth(accountant)).status_code == 403
    people = client.get(base + '/members', headers=auth(owner)).json()
    assert len(people) == 3 and not next(p for p in people if p['role'] == 'owner')['can_manage']
    assert client.patch(base + f'/members/{accountant_id}', headers=auth(admin), json={'role':'admin'}).status_code == 403
    assert client.post(base + '/invitations', headers=auth(admin), json={'email':'escalation@example.com','role':'admin'}).status_code == 403
    assert client.delete(base + f'/members/{owner_id}', headers=auth(admin)).status_code == 403
    assert client.delete(base + f'/members/{admin_id}', headers=auth(admin)).status_code == 403
    assert client.patch(base + f'/members/{accountant_id}', headers=auth(owner), json={'role':'owner'}).status_code == 422
    assert client.post(base + f'/clients/{workspace}/assignments', headers=auth(owner), json={'user_id':accountant_id}).status_code == 204
    assert client.get(base + f'/clients/{workspace}', headers=auth(accountant)).status_code == 200
    assert client.patch(base + f'/members/{accountant_id}', headers=auth(owner), json={'role':'client'}).status_code == 204
    assert client.delete(base + f'/members/{accountant_id}', headers=auth(owner)).status_code == 204
    assert client.get(base + f'/clients/{workspace}', headers=auth(accountant)).status_code == 404
    print('MEMBER_ROLES=PASS; escalation=403; owner/self protected; removal revokes existing session=404')


def test_member_scope_and_client_assignment_limit(client):
    owner, _, firm = sign_up(client, 'scope-owner@example.com', 'Scope')
    outsider, outsider_id, _ = sign_up(client, 'scope-outsider@example.com', 'Other')
    member = _add_member(client, owner, firm, 'scope-member@example.com', 'accountant')
    member_id = client.get('/auth/me', headers=auth(member)).json()['id']
    base = f'/firms/{firm}'
    assert client.get(base + '/members', headers=auth(outsider)).status_code == 404
    assert client.patch(base + f'/members/{outsider_id}', headers=auth(owner), json={'role':'client'}).status_code == 404
    for name in ['One','Two']:
        workspace = create_workspace(client, owner, firm, name)
        assert client.post(base + f'/clients/{workspace}/assignments', headers=auth(owner), json={'user_id':member_id}).status_code == 204
    assert client.patch(base + f'/members/{member_id}', headers=auth(owner), json={'role':'client'}).status_code == 409
    assert client.delete(base + f'/clients/{workspace}/assignments/{member_id}', headers=auth(owner)).status_code == 204
    assert client.patch(base + f'/members/{member_id}', headers=auth(owner), json={'role':'client'}).status_code == 204
    assert client.post(base + f'/clients/{workspace}/assignments', headers=auth(owner), json={'user_id':member_id}).status_code == 409
    print('MEMBER_TENANT_SCOPE=PASS; client multi-workspace assignment=409')


def test_invitation_listing_and_revocation(client):
    owner, _, firm = sign_up(client, 'invite-owner@example.com', 'Invites')
    base = f'/firms/{firm}'
    invite = client.post(base + '/invitations', headers=auth(owner), json={'email':'invited@example.com','role':'client'}).json()
    listed = client.get(base + '/invitations', headers=auth(owner)).json()
    assert len(listed) == 1 and 'invitation_token' not in listed[0] and 'token_hash' not in listed[0]
    assert client.delete(base + '/invitations/' + invite['id'], headers=auth(owner)).status_code == 204
    denied = client.post('/auth/signup', json={'email':'invited@example.com','password':'a-long-test-password',
        'display_name':'Revoked', 'invitation_token':invite['invitation_token']})
    assert denied.status_code == 404
    assert client.get(base + '/invitations', headers=auth(owner)).json() == []
    print('INVITATION_REVOKE=PASS; replay=404; listing contains no invitation secret')


def test_supabase_anonymous_role_cannot_read_app_tables(engine):
    if engine.dialect.name != 'postgresql':
        pytest.skip('PostgreSQL row-level security check')
    with engine.connect() as conn:
        exists = conn.scalar(text("SELECT EXISTS(SELECT 1 FROM pg_roles WHERE rolname='anon')"))
        if not exists:
            pytest.skip('Supabase anon role not present')
        schema = conn.scalar(text('SELECT current_schema()'))
        # Only grant in this disposable test schema, and roll back afterwards.
        assert schema.startswith('pd_test_')
        enabled = conn.scalar(text("SELECT bool_and(relrowsecurity) FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace WHERE n.nspname=current_schema() AND c.relname <> 'alembic_version' AND c.relkind='r'"))
        assert enabled is True
        conn.execute(text("INSERT INTO firms(id, name) VALUES ('00000000-0000-0000-0000-000000000001', 'RLS evidence')"))
        conn.execute(text(f'GRANT USAGE ON SCHEMA "{schema}" TO anon'))
        conn.execute(text('GRANT SELECT ON firms TO anon'))
        conn.execute(text('SET LOCAL ROLE anon'))
        assert conn.scalar(text('SELECT count(*) FROM firms')) == 0
        conn.rollback()
    print('SUPABASE_RLS=PASS; anon role sees zero app rows even with SELECT grant')
