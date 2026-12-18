import { FormEvent, useEffect, useState } from 'react';
import { Firm, ClientWorkspace, Member, Invitation, listMembers, listInvitations,
  inviteMember, revokeInvitation, changeMemberRole, removeMember, assignMember } from './api';

export function MembersPanel({token, firm, clients}: {token: string; firm: Firm; clients: ClientWorkspace[]}) {
  const [members, setMembers] = useState<Member[]>([]);
  const [invitations, setInvitations] = useState<Invitation[]>([]);
  const [error, setError] = useState('');
  const [notice, setNotice] = useState('');
  const [code, setCode] = useState('');
  const [busy, setBusy] = useState(false);
  const [confirm, setConfirm] = useState('');
  async function refresh() {
    const [people, pending] = await Promise.all([listMembers(token, firm.id), listInvitations(token, firm.id)]);
    setMembers(people); setInvitations(pending);
  }
  useEffect(() => {
    let active = true;
    Promise.all([listMembers(token, firm.id), listInvitations(token, firm.id)])
      .then(([people, pending]) => { if (active) {setMembers(people); setInvitations(pending);} })
      .catch(reason => { if (active) setError(reason.message); });
    return () => { active = false; };
  }, [token, firm.id]);
  async function act(action: () => Promise<unknown>, message: string) {
    setBusy(true); setError(''); setNotice('');
    try { await action(); await refresh(); setNotice(message); setConfirm(''); }
    catch (reason) { setError(reason instanceof Error ? reason.message : 'Member update failed'); }
    finally { setBusy(false); }
  }
  async function invite(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = event.currentTarget;
    const data = new FormData(form);
    await act(async () => {
      const result = await inviteMember(token, firm.id, String(data.get('email')), String(data.get('role')));
      setCode(result.invitation_token); form.reset();
    }, 'Invitation created. Share the code privately with the invited person.');
  }
  return <details className="members-panel"><summary>Manage members · {firm.name}</summary>
    <button disabled={busy} onClick={() => act(async () => {}, 'Members refreshed.')}>Refresh members</button>
    {error && <p className="error" role="alert">{error}</p>}
    {notice && <p role="status">{notice}</p>}
    <form className="inline-form" onSubmit={invite}>
      <label>Invite email<input name="email" type="email" required /></label>
      <label>Invitation role<select name="role" defaultValue="accountant">
        <option value="accountant">Accountant</option><option value="client">Client</option>
        {firm.role === 'owner' && <option value="admin">Admin</option>}
      </select></label><button disabled={busy} type="submit">Create invitation</button>
    </form>
    {code && <div className="inline-form"><label>Invitation code<input aria-label="Invitation code" type="password" readOnly value={code} /></label>
      <button onClick={() => navigator.clipboard.writeText(code).then(() => setNotice('Invitation code copied.')).catch(() => setError('Select and copy the invitation code manually.'))}>Copy code</button>
      <button onClick={() => setCode('')}>Dismiss code</button></div>}
    <p>Owners and admins can access every workspace. Accountants need assignments; clients can have one workspace.</p>
    <div className="member-list">{members.map(member => <article className="member-row" key={member.user_id} data-member={member.email}>
      <div><strong>{member.display_name}</strong><p>{member.email}</p></div>
      <label>Role for {member.email}<select value={member.role} disabled={busy || !member.can_manage}
        onChange={event => act(() => changeMemberRole(token, firm.id, member.user_id, event.target.value), 'Role updated.')}>
        {member.role === 'owner' && <option value="owner">Owner</option>}
        {(firm.role === 'owner' || member.role === 'admin') && <option value="admin">Admin</option>}
        <option value="accountant">Accountant</option><option value="client">Client</option>
      </select></label>
      {['accountant', 'client'].includes(member.role) && <fieldset><legend>Workspace access for {member.email}</legend>
        {clients.map(client => <label key={client.id} className="assignment"><input type="checkbox"
          checked={member.client_ids.includes(client.id)} disabled={busy}
          onChange={event => act(() => assignMember(token, firm.id, client.id, member.user_id, event.target.checked), 'Workspace access updated.')} />{client.name}</label>)}
      </fieldset>}
      {member.can_manage && (confirm === member.user_id ? <div>
        <button disabled={busy} onClick={() => act(() => removeMember(token, firm.id, member.user_id), 'Member removed.')}>Confirm removal</button>
        <button onClick={() => setConfirm('')}>Cancel</button>
      </div> : <button disabled={busy} onClick={() => setConfirm(member.user_id)}>Remove member</button>)}
    </article>)}</div>
    <h3>Pending invitations</h3>
    {invitations.length === 0 && <p>No pending invitations.</p>}
    {invitations.map(invite => <div className="inline-form" key={invite.id}>
      <span>{invite.email} · {invite.role} · expires {new Date(invite.expires_at).toLocaleDateString()}</span>
      {(firm.role === 'owner' || invite.role !== 'admin') && <button disabled={busy} onClick={() => act(() => revokeInvitation(token, firm.id, invite.id), 'Invitation revoked.')}>Revoke invitation</button>}
    </div>)}
  </details>;
}
