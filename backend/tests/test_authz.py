from __future__ import annotations

import io
from pathlib import Path

from fastapi.testclient import TestClient
from PIL import Image


def sign_up(
    client: TestClient,
    email: str,
    firm_name: str,
) -> tuple[str, str, str]:
    response = client.post(
        "/auth/signup",
        json={
            "email": email,
            "password": "a-long-test-password",
            "display_name": email.split("@", 1)[0],
            "firm_name": firm_name,
        },
    )
    assert response.status_code == 201, response.text
    body = response.json()
    return body["access_token"], body["user"]["id"], body["firms"][0]["id"]


def auth(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def create_workspace(client: TestClient, token: str, firm_id: str, name: str) -> str:
    response = client.post(
        f"/firms/{firm_id}/clients",
        headers=auth(token),
        json={"name": name},
    )
    assert response.status_code == 201, response.text
    return response.json()["id"]


def test_signup_creates_an_isolated_firm_and_owner_membership(
    client: TestClient,
) -> None:
    token_a, user_a, firm_a = sign_up(client, "owner-a@example.com", "Firm A")
    token_b, user_b, firm_b = sign_up(client, "owner-b@example.com", "Firm B")

    assert user_a != user_b
    assert firm_a != firm_b
    assert client.get("/firms", headers=auth(token_a)).json() == [
        {"id": firm_a, "name": "Firm A", "role": "owner"}
    ]
    assert client.get("/firms", headers=auth(token_b)).json() == [
        {"id": firm_b, "name": "Firm B", "role": "owner"}
    ]


def test_workspace_access_denies_unassigned_same_firm_accountant(
    client: TestClient,
) -> None:
    owner_token, _, firm_id = sign_up(client, "owner@example.com", "Practice")
    workspace_id = create_workspace(client, owner_token, firm_id, "Client A")

    unassigned_token = _add_member(
        client, owner_token, firm_id, "unassigned@example.com", "accountant"
    )
    assert client.get(
        f"/firms/{firm_id}/clients/{workspace_id}",
        headers=auth(unassigned_token),
    ).status_code == 403

    listed = client.get(
        f"/firms/{firm_id}/clients",
        headers=auth(unassigned_token),
    )
    assert listed.status_code == 200
    assert listed.json() == []
    assert client.post(
        f"/firms/{firm_id}/clients",
        headers=auth(unassigned_token),
        json={"name": "Unauthorized Client"},
    ).status_code == 403
    assert client.post(
        f"/firms/{firm_id}/invitations",
        headers=auth(unassigned_token),
        json={"email": "unauthorized@example.com", "role": "accountant"},
    ).status_code == 403


def test_client_member_can_only_access_assigned_workspace(
    client: TestClient,
) -> None:
    owner_token, _, firm_id = sign_up(client, "owner@example.com", "Practice")
    workspace_a = create_workspace(client, owner_token, firm_id, "Client A")
    workspace_b = create_workspace(client, owner_token, firm_id, "Client B")
    client_token = _add_member(
        client, owner_token, firm_id, "client-user@example.com", "client"
    )
    client_user_id = client.get("/auth/me", headers=auth(client_token)).json()["id"]

    assigned = client.post(
        f"/firms/{firm_id}/clients/{workspace_a}/assignments",
        headers=auth(owner_token),
        json={"user_id": client_user_id},
    )
    assert assigned.status_code == 204
    assert client.get(
        f"/firms/{firm_id}/clients/{workspace_a}",
        headers=auth(client_token),
    ).status_code == 200
    assert client.get(
        f"/firms/{firm_id}/clients/{workspace_b}",
        headers=auth(client_token),
    ).status_code == 403


def test_cross_firm_member_is_not_told_another_firm_exists(
    client: TestClient,
) -> None:
    owner_token, _, firm_id = sign_up(client, "owner@example.com", "Firm A")
    other_token, other_user_id, _ = sign_up(
        client, "other@example.com", "Firm B"
    )
    workspace_id = create_workspace(client, owner_token, firm_id, "Client A")

    assignment = client.post(
        f"/firms/{firm_id}/clients/{workspace_id}/assignments",
        headers=auth(owner_token),
        json={"user_id": other_user_id},
    )
    assert assignment.status_code == 404

    response = client.get(
        f"/firms/{firm_id}/clients/{workspace_id}",
        headers=auth(other_token),
    )
    assert response.status_code == 404


def test_authentication_and_invalid_token_are_rejected(client: TestClient) -> None:
    _, _, firm_id = sign_up(client, "owner@example.com", "Practice")
    assert client.get("/firms").status_code == 401
    assert client.get(
        f"/firms/{firm_id}/clients",
        headers=auth("invalid.token"),
    ).status_code == 401


def test_duplicate_signup_is_a_conflict(client: TestClient) -> None:
    sign_up(client, "owner@example.com", "Practice")
    response = client.post(
        "/auth/signup",
        json={
            "email": "OWNER@example.com",
            "password": "a-long-test-password",
            "display_name": "Second Owner",
            "firm_name": "Second Practice",
        },
    )
    assert response.status_code == 409


def test_invitation_signup_joins_only_invited_firm_and_is_one_time(
    client: TestClient,
) -> None:
    owner_token, _, firm_id = sign_up(client, "owner@example.com", "Practice")
    invitation = client.post(
        f"/firms/{firm_id}/invitations",
        headers=auth(owner_token),
        json={"email": "new-accountant@example.com", "role": "accountant"},
    )
    assert invitation.status_code == 201, invitation.text
    invitation_data = invitation.json()

    accepted = client.post(
        "/auth/signup",
        json={
            "email": "new-accountant@example.com",
            "password": "a-long-test-password",
            "display_name": "New Accountant",
            "firm_name": "Must Not Create This Firm",
            "invitation_token": invitation_data["invitation_token"],
        },
    )
    assert accepted.status_code == 201, accepted.text
    assert accepted.json()["firms"] == [
        {"id": firm_id, "name": "Practice", "role": "accountant"}
    ]

    replay = client.post(
        "/auth/signup",
        json={
            "email": "another-user@example.com",
            "password": "a-long-test-password",
            "display_name": "Another User",
            "firm_name": "Another Practice",
            "invitation_token": invitation_data["invitation_token"],
        },
    )
    assert replay.status_code == 404


def test_invitation_email_must_match(client: TestClient) -> None:
    owner_token, _, firm_id = sign_up(client, "owner@example.com", "Practice")
    invitation = client.post(
        f"/firms/{firm_id}/invitations",
        headers=auth(owner_token),
        json={"email": "intended@example.com", "role": "client"},
    )
    assert invitation.status_code == 201

    response = client.post(
        "/auth/signup",
        json={
            "email": "different@example.com",
            "password": "a-long-test-password",
            "display_name": "Different Person",
            "firm_name": "Ignored",
            "invitation_token": invitation.json()["invitation_token"],
        },
    )
    assert response.status_code == 403


def test_existing_user_can_accept_an_invitation(client: TestClient) -> None:
    owner_token, _, firm_id = sign_up(client, "owner@example.com", "Practice")
    user_token, _, own_firm_id = sign_up(
        client, "existing-user@example.com", "Solo Practice"
    )
    invitation = client.post(
        f"/firms/{firm_id}/invitations",
        headers=auth(owner_token),
        json={"email": "existing-user@example.com", "role": "admin"},
    )
    assert invitation.status_code == 201, invitation.text

    accepted = client.post(
        "/auth/accept-invitation",
        headers=auth(user_token),
        json={"token": invitation.json()["invitation_token"]},
    )
    assert accepted.status_code == 204
    memberships = client.get("/firms", headers=auth(user_token)).json()
    assert {membership["id"] for membership in memberships} == {firm_id, own_firm_id}


def test_login_issues_a_token_and_rejects_bad_password(
    client: TestClient,
) -> None:
    sign_up(client, "login-user@example.com", "Practice")
    successful_login = client.post(
        "/auth/login",
        json={"email": "LOGIN-user@example.com", "password": "a-long-test-password"},
    )
    assert successful_login.status_code == 200
    assert client.get(
        "/auth/me",
        headers=auth(successful_login.json()["access_token"]),
    ).status_code == 200

    failed_login = client.post(
        "/auth/login",
        json={"email": "login-user@example.com", "password": "wrong-password"},
    )
    assert failed_login.status_code == 401


def test_upload_validation_dedup_status_and_cross_client_isolation(
    client: TestClient,
) -> None:
    owner_token, _, firm_id = sign_up(client, "uploader@example.com", "Upload Firm")
    workspace_a = create_workspace(client, owner_token, firm_id, "Upload Client A")
    workspace_b = create_workspace(client, owner_token, firm_id, "Upload Client B")
    headers = auth(owner_token)

    image_bytes = io.BytesIO()
    Image.new("RGB", (12, 12), "white").save(image_bytes, format="PNG")
    first_png = image_bytes.getvalue()

    first = client.post(
        f"/firms/{firm_id}/clients/{workspace_a}/documents",
        headers=headers,
        files=[("files", ("same-name.pdf", first_png, "image/png"))],
    )
    assert first.status_code == 202, first.text
    document = first.json()["documents"][0]
    document_id = document["id"]
    assert document["status"] == "Queued"
    assert document["duplicate"] is False
    assert document["sha256"]

    duplicate = client.post(
        f"/firms/{firm_id}/clients/{workspace_a}/documents",
        headers=headers,
        files=[("files", ("renamed-anyway.bin", first_png, "application/octet-stream"))],
    )
    assert duplicate.status_code == 202, duplicate.text
    duplicate_document = duplicate.json()["documents"][0]
    assert duplicate_document["id"] == document_id
    assert duplicate_document["duplicate"] is True

    document_list = client.get(
        f"/firms/{firm_id}/clients/{workspace_a}/documents",
        headers=headers,
    )
    assert document_list.status_code == 200
    assert len(document_list.json()) == 1

    status_response = client.get(
        f"/firms/{firm_id}/clients/{workspace_a}/documents/{document_id}",
        headers=headers,
    )
    assert status_response.status_code == 200
    assert status_response.json()["status"] == "Queued"

    other_workspace = client.get(
        f"/firms/{firm_id}/clients/{workspace_b}/documents",
        headers=headers,
    )
    assert other_workspace.status_code == 200
    assert other_workspace.json() == []
    assert client.get(
        f"/firms/{firm_id}/clients/{workspace_b}/documents/{document_id}",
        headers=headers,
    ).status_code == 404


def test_duplicate_across_firm_is_separate_document(client: TestClient) -> None:
    owner_a, _, firm_a = sign_up(client, "upload-a@example.com", "Firm A")
    owner_b, _, firm_b = sign_up(client, "upload-b@example.com", "Firm B")
    workspace_a = create_workspace(client, owner_a, firm_a, "Client A")
    workspace_b = create_workspace(client, owner_b, firm_b, "Client B")

    image_bytes = io.BytesIO()
    Image.new("RGB", (8, 8), "black").save(image_bytes, format="PNG")
    payload = image_bytes.getvalue()

    first = client.post(
        f"/firms/{firm_a}/clients/{workspace_a}/documents",
        headers=auth(owner_a),
        files=[("files", ("scan.png", payload, "image/png"))],
    )
    second = client.post(
        f"/firms/{firm_b}/clients/{workspace_b}/documents",
        headers=auth(owner_b),
        files=[("files", ("different-name.png", payload, "image/png"))],
    )
    assert first.status_code == 202
    assert second.status_code == 202
    assert first.json()["documents"][0]["id"] != second.json()["documents"][0]["id"]


def test_invalid_magic_bytes_and_corrupt_pdf_are_rejected(
    client: TestClient,
) -> None:
    owner_token, _, firm_id = sign_up(client, "validation@example.com", "Validation Firm")
    workspace_id = create_workspace(
        client, owner_token, firm_id, "Validation Client"
    )

    unsupported = client.post(
        f"/firms/{firm_id}/clients/{workspace_id}/documents",
        headers=auth(owner_token),
        files=[("files", ("invoice.pdf", b"plain text", "application/pdf"))],
    )
    assert unsupported.status_code == 415

    corrupt_path = Path(__file__).parents[2] / "fixtures" / "04_OCR_And_Recovery" / "corrupted_invoice_expected_failure.pdf"
    corrupt = client.post(
        f"/firms/{firm_id}/clients/{workspace_id}/documents",
        headers=auth(owner_token),
        files=[("files", ("damaged.pdf", corrupt_path.read_bytes(), "application/pdf"))],
    )
    assert corrupt.status_code == 422
    assert "corrupted PDF" in corrupt.json()["detail"]


def _add_member(
    client: TestClient,
    owner_token: str,
    firm_id: str,
    email: str,
    role: str,
) -> str:
    invitation = client.post(
        f"/firms/{firm_id}/invitations",
        headers=auth(owner_token),
        json={"email": email, "role": role},
    )
    assert invitation.status_code == 201, invitation.text
    accepted = client.post(
        "/auth/signup",
        json={
            "email": email,
            "password": "a-long-test-password",
            "display_name": email.split("@", 1)[0],
            "invitation_token": invitation.json()["invitation_token"],
        },
    )
    assert accepted.status_code == 201, accepted.text
    assert accepted.json()["firms"][0]["id"] == firm_id
    return accepted.json()["access_token"]
