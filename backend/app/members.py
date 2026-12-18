from uuid import UUID
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.authz import require_firm_admin
from app.database import get_db
from app.models import Membership, MembershipRole, User, WorkspaceAssignment, FirmInvitation
from app.schemas import InvitationRole

router = APIRouter(prefix='/firms/{firm_id}')


class RoleChange(BaseModel):
    role: InvitationRole


@router.get('/members')
def list_members(firm_id: UUID, actor: Membership = Depends(require_firm_admin),
                 db: Session = Depends(get_db)):
    assignments = db.scalars(select(WorkspaceAssignment).where(WorkspaceAssignment.firm_id == firm_id)).all()
    rows = db.execute(select(Membership, User).join(User, User.id == Membership.user_id)
                      .where(Membership.firm_id == firm_id).order_by(User.display_name)).all()
    return [{'user_id': str(user.id), 'display_name': user.display_name, 'email': user.email,
             'role': member.role.value,
             'can_manage': member.role != MembershipRole.OWNER and user.id != actor.user_id
                 and (member.role != MembershipRole.ADMIN or actor.role == MembershipRole.OWNER),
             'client_ids': [str(a.client_id) for a in assignments if a.user_id == user.id]}
            for member, user in rows]


def manageable_member(db, firm_id, user_id, actor):
    target = db.scalar(select(Membership).where(Membership.firm_id == firm_id,
                       Membership.user_id == user_id).with_for_update())
    if target is None:
        raise HTTPException(404, 'Firm member not found')
    if target.role == MembershipRole.OWNER or target.user_id == actor.user_id:
        raise HTTPException(403, 'Cannot change the owner or your own membership')
    if target.role == MembershipRole.ADMIN and actor.role != MembershipRole.OWNER:
        raise HTTPException(403, 'Only an owner can manage admins')
    return target


@router.patch('/members/{user_id}', status_code=204)
def change_role(firm_id: UUID, user_id: UUID, payload: RoleChange,
                actor: Membership = Depends(require_firm_admin), db: Session = Depends(get_db)):
    target = manageable_member(db, firm_id, user_id, actor)
    if payload.role == InvitationRole.ADMIN and actor.role != MembershipRole.OWNER:
        raise HTTPException(403, 'Only an owner can appoint admins')
    if payload.role == InvitationRole.CLIENT:
        assignments = db.scalars(select(WorkspaceAssignment).where(
            WorkspaceAssignment.firm_id == firm_id, WorkspaceAssignment.user_id == user_id)).all()
        if len(assignments) > 1:
            raise HTTPException(409, 'Remove extra workspace assignments before choosing the client role')
    target.role = MembershipRole(payload.role.value)
    db.commit()


@router.delete('/members/{user_id}', status_code=204)
def remove_member(firm_id: UUID, user_id: UUID,
                  actor: Membership = Depends(require_firm_admin), db: Session = Depends(get_db)):
    target = manageable_member(db, firm_id, user_id, actor)
    db.delete(target)
    db.commit()


@router.get('/invitations')
def pending_invitations(firm_id: UUID, actor: Membership = Depends(require_firm_admin),
                        db: Session = Depends(get_db)):
    rows = db.scalars(select(FirmInvitation).where(FirmInvitation.firm_id == firm_id,
        FirmInvitation.accepted_at.is_(None), FirmInvitation.expires_at > datetime.now(timezone.utc))).all()
    return [{'id': str(row.id), 'email': row.email, 'role': row.role.value,
             'expires_at': row.expires_at} for row in rows]


@router.delete('/invitations/{invitation_id}', status_code=204)
def revoke_invitation(firm_id: UUID, invitation_id: UUID,
                      actor: Membership = Depends(require_firm_admin), db: Session = Depends(get_db)):
    invitation = db.scalar(select(FirmInvitation).where(FirmInvitation.firm_id == firm_id,
        FirmInvitation.id == invitation_id).with_for_update())
    if invitation is None:
        raise HTTPException(404, 'Invitation not found')
    if invitation.role == MembershipRole.ADMIN and actor.role != MembershipRole.OWNER:
        raise HTTPException(403, 'Only an owner can manage admin invitations')
    db.delete(invitation)
    db.commit()
