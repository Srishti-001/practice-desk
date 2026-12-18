from __future__ import annotations

import uuid
from dataclasses import dataclass
from typing import Annotated

from fastapi import Depends, Header, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import Settings
from app.database import get_db
from app.models import (
    ClientWorkspace,
    Membership,
    MembershipRole,
    User,
    WorkspaceAssignment,
)
from app.security import read_access_token


@dataclass(frozen=True)
class WorkspaceAccess:
    firm_id: uuid.UUID
    client_id: uuid.UUID
    membership: Membership
    workspace: ClientWorkspace


def get_settings(request: Request) -> Settings:
    return request.app.state.settings


def get_current_user(
    authorization: Annotated[str | None, Header()] = None,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> User:
    unauthorized = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Authentication required",
        headers={"WWW-Authenticate": "Bearer"},
    )
    if authorization is None:
        raise unauthorized

    scheme, separator, token = authorization.partition(" ")
    if not separator or scheme.casefold() != "bearer" or not token:
        raise unauthorized

    user_id = read_access_token(token, settings.secret_key)
    if user_id is None:
        raise unauthorized

    user = db.get(User, user_id)
    if user is None or not user.is_active:
        raise unauthorized
    return user


def get_firm_membership(
    firm_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Membership:
    membership = db.scalar(
        select(Membership).where(
            Membership.firm_id == firm_id,
            Membership.user_id == user.id,
        )
    )
    if membership is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Firm not found",
        )
    return membership


def require_firm_admin(
    membership: Membership = Depends(get_firm_membership),
) -> Membership:
    if membership.role not in (MembershipRole.OWNER, MembershipRole.ADMIN):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Firm owner or admin role required",
        )
    return membership


def get_workspace_access(
    firm_id: uuid.UUID,
    client_id: uuid.UUID,
    membership: Membership = Depends(get_firm_membership),
    db: Session = Depends(get_db),
) -> WorkspaceAccess:
    workspace = db.scalar(
        select(ClientWorkspace).where(
            ClientWorkspace.firm_id == firm_id,
            ClientWorkspace.id == client_id,
        )
    )
    if workspace is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Client workspace not found",
        )

    if membership.role not in (MembershipRole.OWNER, MembershipRole.ADMIN):
        assignment = db.get(
            WorkspaceAssignment,
            {
                "firm_id": firm_id,
                "client_id": client_id,
                "user_id": membership.user_id,
            },
        )
        if assignment is None:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Client workspace access denied",
            )

    return WorkspaceAccess(
        firm_id=firm_id,
        client_id=client_id,
        membership=membership,
        workspace=workspace,
    )
