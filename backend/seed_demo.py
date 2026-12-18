from __future__ import annotations

import os

from app.database import create_database_engine, create_session_factory
from app.models import (
    Base,
    ClientWorkspace,
    Firm,
    Membership,
    MembershipRole,
    User,
    WorkspaceAssignment,
)
from app.security import hash_password


def seed() -> None:
    owner_password = os.environ.get("DEMO_OWNER_PASSWORD")
    accountant_password = os.environ.get("DEMO_ACCOUNTANT_PASSWORD")
    client_password = os.environ.get("DEMO_CLIENT_PASSWORD")
    if not all((owner_password, accountant_password, client_password)):
        raise RuntimeError("Set private DEMO_OWNER_PASSWORD, DEMO_ACCOUNTANT_PASSWORD and DEMO_CLIENT_PASSWORD before seeding")

    settings_database = os.environ.get("DATABASE_URL", "sqlite:///./practice_desk.db")
    engine = create_database_engine(settings_database)
    Base.metadata.create_all(engine)
    factory = create_session_factory(engine)


    with factory() as db:
        firm_a = db.query(Firm).filter(Firm.name == "Juniper Accounting").first()
        if firm_a is None:
            firm_a = Firm(name="Juniper Accounting")
            db.add(firm_a)
            db.flush()

        firm_b = db.query(Firm).filter(Firm.name == "Meridian Practice").first()
        if firm_b is None:
            firm_b = Firm(name="Meridian Practice")
            db.add(firm_b)
            db.flush()

        people = [
            ("demo-owner-a@example.com", "Firm A Owner", owner_password, firm_a, MembershipRole.OWNER),
            ("demo-accountant-a@example.com", "Firm A Accountant", accountant_password, firm_a, MembershipRole.ACCOUNTANT),
            ("demo-client-a@example.com", "Firm A Client", client_password, firm_a, MembershipRole.CLIENT),
            ("demo-owner-b@example.com", "Firm B Owner", owner_password, firm_b, MembershipRole.OWNER),
        ]

        for email, name, password, firm, role in people:
            user = db.query(User).filter(User.email == email).first()
            if user is None:
                user = User(
                    email=email,
                    password_hash=hash_password(password),
                    display_name=name,
                )
                db.add(user)
                db.flush()
            membership = db.query(Membership).filter(
                Membership.firm_id == firm.id,
                Membership.user_id == user.id,
            ).first()
            if membership is None:
                db.add(Membership(
                    firm_id=firm.id,
                    user_id=user.id,
                    role=role,
                ))

        for name in ("Juniper Transit", "Meridian Venue Works", "Cedar Fulfilment"):
            existing = db.query(ClientWorkspace).filter(
                ClientWorkspace.firm_id == firm_a.id,
                ClientWorkspace.name == name,
            ).first()
            if existing is None:
                existing = ClientWorkspace(firm_id=firm_a.id, name=name)
                db.add(existing)
                db.flush()

        juniper = db.query(ClientWorkspace).filter(
            ClientWorkspace.firm_id == firm_a.id,
            ClientWorkspace.name == "Juniper Transit",
        ).first()
        client_user = db.query(User).filter(
            User.email == "demo-client-a@example.com"
        ).first()
        if juniper is not None and client_user is not None:
            assignment = db.query(WorkspaceAssignment).filter(
                WorkspaceAssignment.firm_id == firm_a.id,
                WorkspaceAssignment.client_id == juniper.id,
                WorkspaceAssignment.user_id == client_user.id,
            ).first()
            if assignment is None:
                db.add(WorkspaceAssignment(
                    firm_id=firm_a.id,
                    client_id=juniper.id,
                    user_id=client_user.id,
                ))

        db.commit()


if __name__ == "__main__":
    seed()
