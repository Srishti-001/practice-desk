from __future__ import annotations

import logging
import os
import secrets
import time
import uuid
from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path
from threading import Event, Thread

from fastapi import Depends, FastAPI, File, HTTPException, UploadFile, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.authz import (
    WorkspaceAccess,
    get_current_user,
    get_firm_membership,
    get_workspace_access,
    require_firm_admin,
)
from app.config import DEFAULT_GEMINI_MODEL, Settings
from app.database import create_database_engine, create_session_factory, get_db
from app.models import (
    ClientWorkspace,
    ChatMessage,
    Document,
    DocumentChunk,
    DocumentStatus,
    Extraction,
    ProcessingJob,
    JobStatus,
    FirmInvitation,
    Firm,
    Membership,
    MembershipRole,
    User,
    WorkspaceAssignment,
)
from app.schemas import (
    AssignmentCreate,
    ClientWorkspaceCreate,
    ClientWorkspaceRead,
    FirmRead,
    InvitationAccept,
    InvitationCreate,
    InvitationRead,
    InvitationRole,
    LoginRequest,
    SignUpRequest,
    TokenResponse,
    UserRead,
)
from app.security import (
    create_access_token,
    hash_invitation_token,
    hash_password,
    verify_password,
)
from app.schemas_upload import ChatRequest, DocumentRead, UploadAccepted
from app.schemas_upload import ExtractionRead
from app.upload import UploadValidation, sha256_bytes, store_document
from app.extraction import extract_document
from app.indexing import index_document
from app.retrieval import (
    EmbeddingUnavailableError,
    NO_ANSWER,
    call_gemini,
    cosine,
    embedding_matches,
    embed_text,
    extractive_answer,
    lexical_score,
    reciprocal_rank_fusion,
)
from app.conflicts import detect_conflict
from app.search_cache import SearchCache, build_cache_key
from app.worker import run_worker


logger = logging.getLogger(__name__)


def create_app(settings: Settings | None = None) -> FastAPI:
    app_settings = settings or Settings.from_env()
    engine = create_database_engine(app_settings.database_url)
    session_factory = create_session_factory(engine)

    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncGenerator[None, None]:
        if not app_settings.worker_in_api_process:
            yield
            return

        stop_event = Event()
        worker_thread = Thread(
            name="practice-desk-worker",
            target=run_worker,
            kwargs={
                "settings": app_settings,
                "stop_event": stop_event,
            },
            daemon=True,
        )
        app.state.worker_thread = worker_thread
        worker_thread.start()
        try:
            yield
        finally:
            stop_event.set()
            worker_thread.join(timeout=10)
            if worker_thread.is_alive():
                logger.warning(
                    "In-process worker is still processing after shutdown timeout; "
                    "its lease will allow recovery"
                )

    app = FastAPI(
        title="Practice Desk API",
        version="0.1.0",
        lifespan=lifespan,
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=os.environ.get(
            "CORS_ALLOWED_ORIGINS",
            "http://127.0.0.1:5173,http://localhost:5173",
        ).split(","),
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.state.settings = app_settings
    app.state.engine = engine
    app.state.session_factory = session_factory
    app.state.storage_dir = app_settings.storage_dir
    app.state.search_cache = SearchCache(
        max_entries=app_settings.search_cache_max_entries,
        ttl_seconds=app_settings.search_cache_ttl_seconds,
    )

    @app.get("/health")
    def health() -> dict[str, str]:
        return {"status": "ok"}

    @app.post(
        "/auth/signup",
        response_model=TokenResponse,
        status_code=status.HTTP_201_CREATED,
    )
    def sign_up(
        payload: SignUpRequest,
        db: Session = Depends(get_db),
    ) -> TokenResponse:
        user = User(
            email=str(payload.email),
            password_hash=hash_password(payload.password.get_secret_value()),
            display_name=payload.display_name,
        )
        try:
            invitation: FirmInvitation | None = None
            membership_role = MembershipRole.OWNER
            if payload.invitation_token:
                invitation = _get_valid_invitation(db, payload.invitation_token, lock=True)
                if invitation.email != str(payload.email):
                    raise HTTPException(
                        status_code=status.HTTP_403_FORBIDDEN,
                        detail="Invitation email does not match signup email",
                    )
                firm = db.get(Firm, invitation.firm_id)
                if firm is None:
                    raise HTTPException(
                        status_code=status.HTTP_404_NOT_FOUND,
                        detail="Invited firm not found",
                    )
                membership_role = invitation.role
            else:
                if payload.firm_name is None:
                    raise HTTPException(
                        status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                        detail="firm_name is required when signing up without an invite",
                    )
                firm = Firm(name=payload.firm_name)

            db.add(user)
            if not payload.invitation_token:
                db.add(firm)
            db.flush()

            membership = Membership(
                firm_id=firm.id,
                user_id=user.id,
                role=membership_role,
            )
            db.add(membership)
            if invitation is not None:
                invitation.accepted_at = datetime.now(timezone.utc)
            db.flush()
            db.commit()
        except HTTPException:
            db.rollback()
            raise
        except IntegrityError as error:
            db.rollback()
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="An account with this email already exists",
            ) from error
        db.refresh(user)
        db.refresh(firm)
        db.refresh(membership)
        return _token_response(user, [(firm, membership)], app_settings)

    @app.post(
        "/auth/accept-invitation",
        status_code=status.HTTP_204_NO_CONTENT,
    )
    def accept_invitation(
        payload: InvitationAccept,
        user: User = Depends(get_current_user),
        db: Session = Depends(get_db),
    ) -> None:
        invitation = _get_valid_invitation(db, payload.token, lock=True)
        if invitation.email != user.email:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Invitation email does not match authenticated user",
            )
        existing_membership = db.scalar(
            select(Membership).where(
                Membership.firm_id == invitation.firm_id,
                Membership.user_id == user.id,
            )
        )
        if existing_membership is not None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="User is already a member of this firm",
            )
        db.add(
            Membership(
                firm_id=invitation.firm_id,
                user_id=user.id,
                role=invitation.role,
            )
        )
        invitation.accepted_at = datetime.now(timezone.utc)
        db.commit()

    @app.post("/auth/login", response_model=TokenResponse)
    def log_in(
        payload: LoginRequest,
        db: Session = Depends(get_db),
    ) -> TokenResponse:
        user = db.scalar(select(User).where(User.email == str(payload.email)))
        if (
            user is None
            or not user.is_active
            or not verify_password(
                payload.password.get_secret_value(), user.password_hash
            )
        ):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid email or password",
                headers={"WWW-Authenticate": "Bearer"},
            )

        firms = db.execute(
            select(Firm, Membership)
            .join(Membership, Membership.firm_id == Firm.id)
            .where(Membership.user_id == user.id)
            .order_by(Firm.name)
        ).all()
        return _token_response(user, list(firms), app_settings)

    @app.get("/auth/me", response_model=UserRead)
    def read_me(user: User = Depends(get_current_user)) -> User:
        return user

    @app.get("/firms", response_model=list[FirmRead])
    def list_firms(
        user: User = Depends(get_current_user),
        db: Session = Depends(get_db),
    ) -> list[FirmRead]:
        rows = db.execute(
            select(Firm, Membership)
            .join(Membership, Membership.firm_id == Firm.id)
            .where(Membership.user_id == user.id)
            .order_by(Firm.name)
        ).all()
        return [
            FirmRead(id=firm.id, name=firm.name, role=membership.role)
            for firm, membership in rows
        ]

    @app.get(
        "/firms/{firm_id}/clients",
        response_model=list[ClientWorkspaceRead],
    )
    def list_client_workspaces(
        firm_id: uuid.UUID,
        membership: Membership = Depends(get_firm_membership),
        db: Session = Depends(get_db),
    ) -> list[ClientWorkspace]:
        query = select(ClientWorkspace).where(ClientWorkspace.firm_id == firm_id)
        if membership.role not in (MembershipRole.OWNER, MembershipRole.ADMIN):
            query = query.join(
                WorkspaceAssignment,
                (WorkspaceAssignment.firm_id == ClientWorkspace.firm_id)
                & (WorkspaceAssignment.client_id == ClientWorkspace.id),
            ).where(WorkspaceAssignment.user_id == membership.user_id)
        return list(db.scalars(query.order_by(ClientWorkspace.name)).all())

    @app.post(
        "/firms/{firm_id}/clients",
        response_model=ClientWorkspaceRead,
        status_code=status.HTTP_201_CREATED,
        dependencies=[Depends(require_firm_admin)],
    )
    def create_client_workspace(
        firm_id: uuid.UUID,
        payload: ClientWorkspaceCreate,
        db: Session = Depends(get_db),
    ) -> ClientWorkspace:
        workspace = ClientWorkspace(firm_id=firm_id, name=payload.name)
        db.add(workspace)
        try:
            db.commit()
        except IntegrityError as error:
            db.rollback()
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="A client workspace with this name already exists",
            ) from error
        db.refresh(workspace)
        return workspace

    @app.get(
        "/firms/{firm_id}/clients/{client_id}",
        response_model=ClientWorkspaceRead,
    )
    def read_client_workspace(
        access: WorkspaceAccess = Depends(get_workspace_access),
    ) -> ClientWorkspace:
        return access.workspace

    @app.post(
        "/firms/{firm_id}/invitations",
        response_model=InvitationRead,
        status_code=status.HTTP_201_CREATED,
    )
    def create_invitation(
        firm_id: uuid.UUID,
        payload: InvitationCreate,
        membership: Membership = Depends(require_firm_admin),
        db: Session = Depends(get_db),
    ) -> InvitationRead:
        if payload.role == InvitationRole.ADMIN and membership.role != MembershipRole.OWNER:
            raise HTTPException(403, 'Only an owner can invite admins')
        existing_user = db.scalar(select(User).where(User.email == str(payload.email)))
        if existing_user is not None:
            existing_membership = db.scalar(
                select(Membership).where(
                    Membership.firm_id == firm_id,
                    Membership.user_id == existing_user.id,
                )
            )
            if existing_membership is not None:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail="User is already a member of this firm",
                )
        raw_token = secrets.token_urlsafe(32)
        invitation = FirmInvitation(
            firm_id=firm_id,
            email=str(payload.email),
            role=MembershipRole(payload.role.value),
            token_hash=hash_invitation_token(raw_token),
            expires_at=datetime.now(timezone.utc) + timedelta(hours=72),
            created_by_user_id=membership.user_id,
        )
        db.add(invitation)
        db.commit()
        db.refresh(invitation)
        return InvitationRead(
            id=invitation.id,
            email=invitation.email,
            role=InvitationRole(invitation.role.value),
            invitation_token=raw_token,
            expires_at=invitation.expires_at,
        )

    @app.post(
        "/firms/{firm_id}/clients/{client_id}/assignments",
        status_code=status.HTTP_204_NO_CONTENT,
        dependencies=[Depends(require_firm_admin)],
    )
    def assign_member(
        firm_id: uuid.UUID,
        client_id: uuid.UUID,
        payload: AssignmentCreate,
        db: Session = Depends(get_db),
    ) -> None:
        _ensure_workspace_exists(db, firm_id, client_id)
        target_membership = db.scalar(
            select(Membership).where(
                Membership.firm_id == firm_id,
                Membership.user_id == payload.user_id,
            ).with_for_update()
        )
        if target_membership is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Firm member not found",
            )
        if target_membership.role in (MembershipRole.OWNER, MembershipRole.ADMIN):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Firm owners and admins already have workspace access",
            )
        if target_membership.role == MembershipRole.CLIENT:
            existing_client_assignment = db.scalar(
                select(WorkspaceAssignment).where(
                    WorkspaceAssignment.firm_id == firm_id,
                    WorkspaceAssignment.user_id == payload.user_id,
                    WorkspaceAssignment.client_id != client_id,
                )
            )
            if existing_client_assignment is not None:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail="A client member can only be assigned to one workspace",
                )

        db.merge(
            WorkspaceAssignment(
                firm_id=firm_id,
                client_id=client_id,
                user_id=payload.user_id,
            )
        )
        db.commit()

    @app.delete(
        "/firms/{firm_id}/clients/{client_id}/assignments/{user_id}",
        status_code=status.HTTP_204_NO_CONTENT,
        dependencies=[Depends(require_firm_admin)],
    )
    def unassign_member(
        firm_id: uuid.UUID,
        client_id: uuid.UUID,
        user_id: uuid.UUID,
        db: Session = Depends(get_db),
    ) -> None:
        _ensure_workspace_exists(db, firm_id, client_id)
        assignment = db.get(
            WorkspaceAssignment,
            {"firm_id": firm_id, "client_id": client_id, "user_id": user_id},
        )
        if assignment is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Workspace assignment not found",
            )
        db.delete(assignment)
        db.commit()

    @app.post(
        "/firms/{firm_id}/clients/{client_id}/documents",
        response_model=UploadAccepted,
        status_code=status.HTTP_202_ACCEPTED,
    )
    async def upload_documents(
        access: WorkspaceAccess = Depends(get_workspace_access),
        files: list[UploadFile] = File(...),
        db: Session = Depends(get_db),
    ) -> UploadAccepted:
        if not files:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="At least one file is required",
            )

        validator = UploadValidation(
            app_settings.max_upload_bytes,
            app_settings.max_pdf_pages,
        )
        results: list[DocumentRead] = []
        pdf_count = len(
            db.scalars(
                select(Document).where(
                    Document.firm_id == access.firm_id,
                    Document.client_id == access.client_id,
                    Document.content_type == "application/pdf",
                )
            ).all()
        )

        for upload in files:
            data, content_type, page_count = await validator.read_and_validate(upload)
            digest = sha256_bytes(data)
            existing = db.scalar(
                select(Document).where(
                    Document.firm_id == access.firm_id,
                    Document.client_id == access.client_id,
                    Document.sha256 == digest,
                )
            )
            if existing is not None:
                results.append(
                    _document_read(existing, duplicate=True)
                )
                continue

            if (
                content_type == "application/pdf"
                and pdf_count >= app_settings.max_pdfs_per_client
            ):
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail=(
                        "PDF limit reached for this client workspace "
                        f"(limit: {app_settings.max_pdfs_per_client})"
                    ),
                )

            document = Document(
                firm_id=access.firm_id,
                client_id=access.client_id,
                original_filename=(upload.filename or "unnamed")[:255],
                sha256=digest,
                content_type=content_type,
                size_bytes=len(data),
                page_count=page_count,
                status=DocumentStatus.QUEUED,
            )
            db.add(document)
            db.flush()
            db.add(
                ProcessingJob(
                    firm_id=access.firm_id,
                    client_id=access.client_id,
                    document_id=document.id,
                    status=JobStatus.QUEUED,
                    attempt_count=0,
                    max_attempts=app_settings.job_max_attempts,
                )
            )
            try:
                document.stored_path = store_document(
                    app_settings.storage_dir,
                    access.firm_id,
                    access.client_id,
                    document.id,
                    content_type,
                    data,
                )
                db.commit()
            except Exception as error:
                db.rollback()
                if document.stored_path:
                    stored_file = Path(document.stored_path)
                    if stored_file.is_file():
                        stored_file.unlink()
                raise HTTPException(
                    status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                    detail="Could not persist the uploaded file",
                ) from error
            db.refresh(document)
            pdf_count += 1 if content_type == "application/pdf" else 0
            results.append(_document_read(document, duplicate=False))

        return UploadAccepted(documents=results)

    @app.get(
        "/firms/{firm_id}/clients/{client_id}/documents",
        response_model=list[DocumentRead],
    )
    def list_documents(
        access: WorkspaceAccess = Depends(get_workspace_access),
        db: Session = Depends(get_db),
    ) -> list[DocumentRead]:
        documents = db.scalars(
            select(Document)
            .where(
                Document.firm_id == access.firm_id,
                Document.client_id == access.client_id,
            )
            .order_by(Document.created_at.desc())
        ).all()
        return [_document_read(document, duplicate=False) for document in documents]

    @app.get(
        "/firms/{firm_id}/clients/{client_id}/documents/{document_id}/job",
    )
    def get_processing_job(
        document_id: uuid.UUID,
        access: WorkspaceAccess = Depends(get_workspace_access),
        db: Session = Depends(get_db),
    ) -> dict:
        job = db.scalar(
            select(ProcessingJob).where(
                ProcessingJob.firm_id == access.firm_id,
                ProcessingJob.client_id == access.client_id,
                ProcessingJob.document_id == document_id,
            )
        )
        if job is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Processing job not found",
            )
        document = db.get(Document, document_id)
        return {
            "document_id": str(document_id),
            "status": job.status.value,
            "document_status": document.status.value if document is not None else None,
            "attempt_count": job.attempt_count,
            "max_attempts": job.max_attempts,
            "failure_stage": job.failure_stage,
            "error_message": job.error_message,
            "next_attempt_at": job.next_attempt_at.isoformat(),
        }

    @app.get(
        "/firms/{firm_id}/clients/{client_id}/documents/{document_id}",
        response_model=DocumentRead,
    )
    def get_document(
        document_id: uuid.UUID,
        access: WorkspaceAccess = Depends(get_workspace_access),
        db: Session = Depends(get_db),
    ) -> DocumentRead:
        document = db.scalar(
            select(Document).where(
                Document.firm_id == access.firm_id,
                Document.client_id == access.client_id,
                Document.id == document_id,
            )
        )
        if document is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Document not found",
            )
        return _document_read(document, duplicate=False)

    @app.get(
        "/firms/{firm_id}/clients/{client_id}/documents/{document_id}/original",
    )
    def get_original_document(
        document_id: uuid.UUID,
        access: WorkspaceAccess = Depends(get_workspace_access),
        db: Session = Depends(get_db),
    ) -> FileResponse:
        document = db.scalar(
            select(Document).where(
                Document.firm_id == access.firm_id,
                Document.client_id == access.client_id,
                Document.id == document_id,
            )
        )
        if document is None or not document.stored_path:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Original document not found",
            )
        path = Path(document.stored_path)
        if not path.is_file():
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Original document not found",
            )
        media_type = document.content_type
        return FileResponse(
            path=str(path),
            media_type=media_type,
            filename=document.original_filename,
        )

    @app.post(
            "/firms/{firm_id}/clients/{client_id}/documents/{document_id}/extract",
            response_model=ExtractionRead,
    )
    def extract_document_endpoint(
            document_id: uuid.UUID,
            access: WorkspaceAccess = Depends(get_workspace_access),
            db: Session = Depends(get_db),
    ) -> ExtractionRead:
            document = db.scalar(
                select(Document).where(
                    Document.firm_id == access.firm_id,
                    Document.client_id == access.client_id,
                    Document.id == document_id,
                )
            )
            if document is None:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="Document not found",
                )
            if not document.stored_path:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail="Stored file is missing",
                )

            existing = db.scalar(
                select(Extraction).where(
                    Extraction.firm_id == access.firm_id,
                    Extraction.client_id == access.client_id,
                    Extraction.document_id == document_id,
                )
            )
            if existing is not None:
                existing_chunks = db.scalars(
                    select(DocumentChunk).where(
                        DocumentChunk.firm_id == access.firm_id,
                        DocumentChunk.client_id == access.client_id,
                        DocumentChunk.document_id == document_id,
                    )
                ).all()
                needs_reindex = not existing_chunks or any(
                    not chunk.indexed
                    or not embedding_matches(
                        chunk.embedding,
                        app_settings.embedding_provider,
                        app_settings.embedding_model,
                    )
                    for chunk in existing_chunks
                )
                if needs_reindex:
                    index_document(
                        db,
                        access.firm_id,
                        access.client_id,
                        document_id,
                        app_settings.embedding_model,
                        app_settings.embedding_provider,
                    )
                document.status = DocumentStatus.READY
                document.failure_stage = None
                document.error_message = None
                db.commit()
                return ExtractionRead(**existing.payload)

            document.status = DocumentStatus.PROCESSING
            document.failure_stage = None
            document.error_message = None
            db.commit()
            try:
                payload = extract_document(
                    document_id,
                    document.stored_path,
                    document.content_type,
                )
                output = Extraction(
                    firm_id=access.firm_id,
                    client_id=access.client_id,
                    document_id=document_id,
                    payload=payload,
                )
                db.merge(output)
                db.flush()
                index_document(
                    db,
                    access.firm_id,
                    access.client_id,
                    document_id,
                    app_settings.embedding_model,
                    app_settings.embedding_provider,
                )
                document.status = DocumentStatus.READY
                db.commit()
            except Exception as error:
                db.rollback()
                document = db.get(Document, document_id)
                if document is not None:
                    document.status = DocumentStatus.FAILED
                    document.failure_stage = "extraction"
                    document.error_message = type(error).__name__
                    db.commit()
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                    detail="Document extraction failed",
                ) from error

            return ExtractionRead(**payload)

    @app.get(
            "/firms/{firm_id}/clients/{client_id}/documents/{document_id}/extraction",
            response_model=ExtractionRead,
    )
    def get_extraction(
            document_id: uuid.UUID,
            access: WorkspaceAccess = Depends(get_workspace_access),
            db: Session = Depends(get_db),
    ) -> ExtractionRead:
            document = db.scalar(
                select(Document).where(
                    Document.firm_id == access.firm_id,
                    Document.client_id == access.client_id,
                    Document.id == document_id,
                )
            )
            if document is None:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="Document not found",
                )
            extraction = db.scalar(
                select(Extraction).where(
                    Extraction.firm_id == access.firm_id,
                    Extraction.client_id == access.client_id,
                    Extraction.document_id == document_id,
                )
            )
            if extraction is None:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="Extraction not found",
                )
            return ExtractionRead(**extraction.payload)

    @app.get(
            "/firms/{firm_id}/clients/{client_id}/documents/{document_id}/extraction.json",
    )
    def get_extraction_json(
            document_id: uuid.UUID,
            access: WorkspaceAccess = Depends(get_workspace_access),
            db: Session = Depends(get_db),
    ) -> dict:
            return get_extraction(document_id, access, db).model_dump()

    @app.post("/firms/{firm_id}/clients/{client_id}/chat")
    def chat(
        payload: ChatRequest,
        access: WorkspaceAccess = Depends(get_workspace_access),
        db: Session = Depends(get_db),
        user: User = Depends(get_current_user),
    ) -> dict:
        query = payload.query.strip()
        top_k = max(1, min(payload.top_k, 10))
        if not query:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Query must not be blank",
            )

        document_scope = None
        if payload.document_id:
            document_scope = uuid.UUID(payload.document_id)

        normalized_query = " ".join(query.casefold().split())
        cache_key = build_cache_key(
            firm_id=str(access.firm_id),
            client_id=str(access.client_id),
            normalized_query=normalized_query,
            document_scope=str(document_scope) if document_scope else "all",
            top_k=top_k,
            index_version=access.workspace.index_version,
            embedding_model=app_settings.embedding_model,
            embedding_provider=app_settings.embedding_provider,
            llm_model=os.environ.get("GEMINI_MODEL", DEFAULT_GEMINI_MODEL),
            prompt_version=app_settings.llm_prompt_version,
        )
        cache_started = time.perf_counter()
        cached_embedding = app.state.search_cache.get(cache_key)
        cache_status = "HIT" if cached_embedding is not None else "MISS"
        query_embedding = None
        if cached_embedding is not None:
            query_embedding = cached_embedding
        else:
            try:
                query_embedding = embed_text(
                    query,
                    app_settings.embedding_model,
                    app_settings.embedding_provider,
                )
                app.state.search_cache.put(cache_key, query_embedding)
            except EmbeddingUnavailableError as error:
                logger.warning(
                    "Embeddings unavailable for provider %s; using keyword-only retrieval (%s)",
                    app_settings.embedding_provider,
                    type(error).__name__,
                )

        chunk_query = select(DocumentChunk).where(
            DocumentChunk.firm_id == access.firm_id,
            DocumentChunk.client_id == access.client_id,
            DocumentChunk.indexed.is_(True),
        )
        if document_scope is not None:
            chunk_query = chunk_query.where(
                DocumentChunk.document_id == document_scope
            )

        chunks = db.scalars(chunk_query).all()
        ready_ids = set(
            db.scalars(
                select(Document.id).where(
                    Document.firm_id == access.firm_id,
                    Document.client_id == access.client_id,
                    Document.status == DocumentStatus.READY,
                )
            ).all()
        )
        chunks = [chunk for chunk in chunks if chunk.document_id in ready_ids]
        retrieval_mode = (
            "hybrid" if query_embedding is not None else "keyword_only"
        )
        fallback_used = retrieval_mode == "keyword_only"
        if not chunks:
            answer = {
                "answer": NO_ANSWER,
                "citations": [],
                "mode": "extractive",
            }
        else:
            lexical = []
            vector = []
            has_compatible_vectors = query_embedding is not None and any(
                embedding_matches(
                    chunk.embedding,
                    app_settings.embedding_provider,
                    app_settings.embedding_model,
                )
                for chunk in chunks
            )
            if not has_compatible_vectors:
                retrieval_mode = "keyword_only"
                fallback_used = True
            for chunk in chunks:
                score = lexical_score(query, chunk.text)
                if score > 0:
                    lexical.append((str(chunk.id), score))
                if query_embedding is not None and embedding_matches(
                    chunk.embedding,
                    app_settings.embedding_provider,
                    app_settings.embedding_model,
                ):
                    score = cosine(query_embedding, chunk.embedding or {})
                    if score > 0:
                        vector.append((str(chunk.id), score))
            ranked_ids = reciprocal_rank_fusion(lexical, vector)[:top_k]
            chunk_by_id = {str(chunk.id): chunk for chunk in chunks}
            evidence = []
            for chunk_id in ranked_ids:
                chunk = chunk_by_id[chunk_id]
                evidence.append({
                    "chunk_id": str(chunk.id),
                    "document_id": str(chunk.document_id),
                    "page_start": chunk.page_start,
                    "page_end": chunk.page_end,
                    "parent_section": chunk.parent_section,
                    "text": chunk.text,
                })

            gemini = call_gemini(query, evidence) if evidence else None
            if not evidence:
                answer = extractive_answer(query, evidence)
            elif gemini is not None:
                evidence_ids = {item["chunk_id"] for item in evidence}
                valid_ids = [
                    chunk_id
                    for chunk_id in gemini.get("chunk_ids", [])
                    if chunk_id in evidence_ids
                ]
                if valid_ids:
                    evidence_by_id = {item["chunk_id"]: item for item in evidence}
                    answer = {
                        "answer": gemini["answer"],
                        "citations": [
                            {
                                "chunk_id": chunk_id,
                                "document_id": evidence_by_id[chunk_id]["document_id"],
                                "page": evidence_by_id[chunk_id]["page_start"],
                                "passage": evidence_by_id[chunk_id]["text"][:500],
                                "parent_section": evidence_by_id[chunk_id]["parent_section"],
                            }
                            for chunk_id in valid_ids
                        ],
                        "mode": "gemini",
                    }
                elif gemini["answer"] == NO_ANSWER:
                    answer = {
                        "answer": NO_ANSWER,
                        "citations": [],
                        "mode": "gemini",
                    }
                else:
                    answer = extractive_answer(query, evidence)
                    fallback_used = True
            else:
                answer = extractive_answer(query, evidence)
                fallback_used = True
            conflict = detect_conflict(evidence)
            if conflict is not None:
                answer["conflict"] = conflict

        db.add(
            ChatMessage(
                firm_id=access.firm_id,
                client_id=access.client_id,
                user_id=user.id,
                role="user",
                content=query,
                citations=None,
            )
        )
        db.add(
            ChatMessage(
                firm_id=access.firm_id,
                client_id=access.client_id,
                user_id=user.id,
                role="assistant",
                content=answer["answer"],
                citations=answer["citations"],
            )
        )
        db.commit()
        return {
            "query": query,
            "document_scope": str(document_scope) if document_scope else "all",
            "answer": answer["answer"],
            "citations": answer["citations"],
            "mode": answer["mode"],
            "retrieval_mode": retrieval_mode,
            "fallback": fallback_used,
            "conflict": answer.get("conflict"),
            "cache": cache_status,
            "compute_time_ms": round(
                (time.perf_counter() - cache_started) * 1000,
                3,
            ),
        }

    @app.get("/firms/{firm_id}/clients/{client_id}/chat")
    def chat_history(
        access: WorkspaceAccess = Depends(get_workspace_access),
        db: Session = Depends(get_db),
    ) -> list[dict]:
        messages = db.scalars(
            select(ChatMessage)
            .where(
                ChatMessage.firm_id == access.firm_id,
                ChatMessage.client_id == access.client_id,
            )
            .order_by(ChatMessage.created_at.asc())
        ).all()
        return [
            {
                "id": str(message.id),
                "role": message.role,
                "content": message.content,
                "citations": message.citations,
                "created_at": message.created_at.isoformat(),
            }
            for message in messages
        ]

    @app.delete(
        "/firms/{firm_id}/clients/{client_id}/documents/{document_id}",
        status_code=status.HTTP_204_NO_CONTENT,
    )
    def remove_document(
        document_id: uuid.UUID,
        membership: Membership = Depends(require_firm_admin),
        access: WorkspaceAccess = Depends(get_workspace_access),
        db: Session = Depends(get_db),
    ) -> None:
        document = db.scalar(
            select(Document).where(
                Document.firm_id == access.firm_id,
                Document.client_id == access.client_id,
                Document.id == document_id,
            )
        )
        if document is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Document not found",
            )
        stored_path = document.stored_path
        db.delete(document)
        access.workspace.index_version += 1
        db.commit()
        if stored_path:
            path = Path(stored_path)
            if path.is_file():
                path.unlink()
        app.state.search_cache.clear()

    from app.citations import router as citation_router
    app.include_router(citation_router)
    from app.members import router as member_router
    app.include_router(member_router)
    return app


def _ensure_workspace_exists(
    db: Session, firm_id: uuid.UUID, client_id: uuid.UUID
) -> None:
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


def _document_read(document: Document, *, duplicate: bool) -> DocumentRead:
    return DocumentRead(
        id=document.id,
        original_filename=document.original_filename,
        sha256=document.sha256,
        content_type=document.content_type,
        size_bytes=document.size_bytes,
        page_count=document.page_count,
        status=document.status.value,
        failure_stage=document.failure_stage,
        error_message=document.error_message,
        created_at=document.created_at,
        duplicate=duplicate,
    )


def _get_valid_invitation(
    db: Session, token: str, *, lock: bool = False
) -> FirmInvitation:
    statement = select(FirmInvitation).where(
        FirmInvitation.token_hash == hash_invitation_token(token)
    )
    if lock:
        statement = statement.with_for_update()
    invitation = db.scalar(statement)
    if invitation is None or invitation.accepted_at is not None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Invitation not found",
        )

    expires_at = invitation.expires_at
    if expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=timezone.utc)
    if expires_at <= datetime.now(timezone.utc):
        raise HTTPException(
            status_code=status.HTTP_410_GONE,
            detail="Invitation has expired",
        )
    return invitation


def _token_response(
    user: User,
    firms: list[tuple[Firm, Membership]],
    settings: Settings,
) -> TokenResponse:
    return TokenResponse(
        access_token=create_access_token(
            user.id,
            settings.secret_key,
            settings.access_token_ttl_seconds,
        ),
        user=UserRead.model_validate(user),
        firms=[
            FirmRead(id=firm.id, name=firm.name, role=membership.role)
            for firm, membership in firms
        ],
    )
