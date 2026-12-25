import hashlib
import secrets
import time

from fastapi import APIRouter, Depends, Header
from sqlalchemy import delete
from sqlalchemy.dialects.postgresql import insert as postgresql_insert
from sqlalchemy.dialects.sqlite import insert as sqlite_insert
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.db import get_db
from app.core.deps import CurrentDeveloper, CurrentUser
from app.core.errors import Forbidden, NotFound, RateLimited, ValidationError
from app.core.utils import new_id, unique_slug, utcnow
from app.models import (
    App,
    AppInstallation,
    DeveloperTestStore,
    DeveloperTestStoreLog,
    DeveloperTestStoreLogRateLimit,
    OAuthClient,
    User,
)
from app.schemas.models import (
    AppCreateIn,
    AppOut,
    AppUpdateIn,
    DeveloperTestStoreCreateIn,
    DeveloperTestStoreCreatedOut,
    DeveloperTestStoreLogIn,
    DeveloperTestStoreLogOut,
    DeveloperTestStoreOut,
    MessageOut,
    OAuthClientCreateIn,
    OAuthClientOut,
)
from app.services import audit
from app.services.developer_sandbox import seeded_fixture_data
from app.services.notifications import notify_admins

router = APIRouter(prefix="/developer", tags=["developer"])


@router.post("/enable")
def enable_developer(user: CurrentUser, db: Session = Depends(get_db)):
    if user.developer_enabled or user.role in ("developer", "admin"):
        return {
            "message": "Developer access already enabled",
            "role": user.role,
            "developer_enabled": user.developer_enabled,
        }
    user.developer_enabled = True
    audit.record(db, user, "developer.enabled", "user", user.id)
    db.commit()
    return {"message": "Developer access enabled", "role": user.role, "developer_enabled": True}


def _owned_app(db: Session, user: User, app_id: str) -> App:
    app = db.get(App, app_id)
    if not app:
        raise NotFound("App not found")
    if app.developer_user_id != user.id and user.role != "admin":
        raise NotFound("App not found")
    return app


@router.get("/apps", response_model=list[AppOut])
def my_apps(user: CurrentDeveloper, db: Session = Depends(get_db)):
    rows = (
        db.query(App)
        .filter(App.developer_user_id == user.id)
        .order_by(App.updated_at.desc())
        .all()
    )
    return [AppOut.model_validate(a) for a in rows]


@router.post("/apps", response_model=AppOut, status_code=201)
def create_app(payload: AppCreateIn, user: CurrentDeveloper, db: Session = Depends(get_db)):
    slug = unique_slug(db, App, payload.name)
    app = App(
        developer_user_id=user.id,
        slug=slug,
        name=payload.name.strip(),
        tagline=payload.tagline.strip(),
        description=payload.description.strip(),
        category=payload.category.strip(),
        website_url=payload.website_url.strip(),
        scopes=payload.scopes,
        status="draft",
        app_type=payload.app_type.strip(),
        pricing_model=payload.pricing_model,
        price_paise=payload.price_paise,
        trial_days=payload.trial_days,
        version=payload.version.strip() or "1.0.0",
        config_schema=payload.config_schema,
        default_config=payload.default_config,
        extension_slots=payload.extension_slots,
        compatibility=payload.compatibility,
        benefits=payload.benefits,
        permissions_explained=payload.permissions_explained,
        docs_url=payload.docs_url.strip(),
        support_email=payload.support_email.strip(),
        execution_mode="external",
    )
    db.add(app)
    audit.record(db, user, "app.created", "app", app.id, {"name": app.name})
    db.commit()
    db.refresh(app)
    return AppOut.model_validate(app)


def _owned_test_store(db: Session, user: User, store_id: str) -> DeveloperTestStore:
    store = (
        db.query(DeveloperTestStore)
        .filter(
            DeveloperTestStore.id == store_id,
            DeveloperTestStore.developer_user_id == user.id,
        )
        .first()
    )
    if not store:
        raise NotFound("Test store not found")
    return store


def _new_test_credential() -> str:
    return "mw_test_" + secrets.token_urlsafe(32)


def _check_test_store_log_rate_limit(db: Session, store_id: str) -> None:
    if not settings.rate_limit_enabled:
        return
    now = int(time.time())
    window_start = now - now % 60
    table = DeveloperTestStoreLogRateLimit.__table__
    dialect = db.get_bind().dialect.name
    if dialect == "sqlite":
        statement = sqlite_insert(table)
    elif dialect == "postgresql":
        statement = postgresql_insert(table)
    else:
        raise RuntimeError(f"Test Store rate limiting is unsupported for database dialect {dialect}")
    statement = (
        statement.values(test_store_id=store_id, window_start=window_start, request_count=1)
        .on_conflict_do_update(
            index_elements=[table.c.test_store_id, table.c.window_start],
            set_={"request_count": table.c.request_count + 1},
        )
        .returning(table.c.request_count)
    )
    request_count = db.execute(statement).scalar_one()
    db.execute(
        delete(table).where(
            table.c.test_store_id == store_id,
            table.c.window_start < window_start - 60,
        )
    )
    db.commit()
    limit = max(1, settings.test_store_log_requests_per_minute)
    if request_count > limit:
        retry_after = max(1, window_start + 60 - now)
        raise RateLimited(
            f"Test Store log limit exceeded. Try again in {retry_after} seconds.",
            retry_after=retry_after,
        )


@router.get("/test-stores", response_model=list[DeveloperTestStoreOut])
def list_test_stores(user: CurrentDeveloper, db: Session = Depends(get_db)):
    return (
        db.query(DeveloperTestStore)
        .filter(DeveloperTestStore.developer_user_id == user.id)
        .order_by(DeveloperTestStore.created_at.desc())
        .all()
    )


@router.post(
    "/test-stores",
    response_model=DeveloperTestStoreCreatedOut,
    status_code=201,
)
def create_test_store(
    payload: DeveloperTestStoreCreateIn,
    user: CurrentDeveloper,
    db: Session = Depends(get_db),
):
    app = _owned_app(db, user, payload.app_id)
    credential = _new_test_credential()
    store = DeveloperTestStore(
        id=new_id(),
        developer_user_id=user.id,
        app_id=app.id,
        name=payload.name.strip(),
        fixture_data={},
        credential_hash=hashlib.sha256(credential.encode()).hexdigest(),
    )
    store.fixture_data = seeded_fixture_data(store.id)
    db.add(store)
    audit.record(db, user, "developer.test_store_created", "developer_test_store", store.id)
    db.commit()
    db.refresh(store)
    return DeveloperTestStoreCreatedOut(store=store, test_credential=credential)


@router.get("/test-stores/{store_id}", response_model=DeveloperTestStoreOut)
def get_test_store(store_id: str, user: CurrentDeveloper, db: Session = Depends(get_db)):
    return _owned_test_store(db, user, store_id)


@router.post(
    "/test-stores/{store_id}/reset",
    response_model=DeveloperTestStoreCreatedOut,
)
def reset_test_store(store_id: str, user: CurrentDeveloper, db: Session = Depends(get_db)):
    store = _owned_test_store(db, user, store_id)
    credential = _new_test_credential()
    store.fixture_data = seeded_fixture_data(store.id)
    store.credential_hash = hashlib.sha256(credential.encode()).hexdigest()
    store.last_reset_at = utcnow()
    store.status = "active"
    store.suspended_at = None
    db.query(DeveloperTestStoreLog).filter(
        DeveloperTestStoreLog.test_store_id == store.id
    ).delete(synchronize_session=False)
    audit.record(db, user, "developer.test_store_reset", "developer_test_store", store.id)
    db.commit()
    db.refresh(store)
    return DeveloperTestStoreCreatedOut(store=store, test_credential=credential)


@router.post("/test-stores/{store_id}/suspend", response_model=DeveloperTestStoreOut)
def suspend_test_store(store_id: str, user: CurrentDeveloper, db: Session = Depends(get_db)):
    store = _owned_test_store(db, user, store_id)
    store.status = "suspended"
    store.suspended_at = utcnow()
    audit.record(db, user, "developer.test_store_suspended", "developer_test_store", store.id)
    db.commit()
    db.refresh(store)
    return store


@router.post("/test-stores/{store_id}/resume", response_model=DeveloperTestStoreOut)
def resume_test_store(store_id: str, user: CurrentDeveloper, db: Session = Depends(get_db)):
    store = _owned_test_store(db, user, store_id)
    store.status = "active"
    store.suspended_at = None
    audit.record(db, user, "developer.test_store_resumed", "developer_test_store", store.id)
    db.commit()
    db.refresh(store)
    return store


@router.delete("/test-stores/{store_id}", response_model=MessageOut)
def delete_test_store(store_id: str, user: CurrentDeveloper, db: Session = Depends(get_db)):
    store = _owned_test_store(db, user, store_id)
    store_id = store.id
    db.query(DeveloperTestStoreLog).filter(
        DeveloperTestStoreLog.test_store_id == store_id
    ).delete(synchronize_session=False)
    db.query(DeveloperTestStoreLogRateLimit).filter(
        DeveloperTestStoreLogRateLimit.test_store_id == store_id
    ).delete(synchronize_session=False)
    db.delete(store)
    audit.record(db, user, "developer.test_store_deleted", "developer_test_store", store_id)
    db.commit()
    return MessageOut(message="Test store deleted")


@router.get(
    "/test-stores/{store_id}/logs",
    response_model=list[DeveloperTestStoreLogOut],
)
def test_store_logs(store_id: str, user: CurrentDeveloper, db: Session = Depends(get_db)):
    store = _owned_test_store(db, user, store_id)
    return (
        db.query(DeveloperTestStoreLog)
        .filter(DeveloperTestStoreLog.test_store_id == store.id)
        .order_by(DeveloperTestStoreLog.created_at.desc())
        .limit(100)
        .all()
    )


@router.post("/test-stores/{store_id}/logs", response_model=DeveloperTestStoreLogOut, status_code=201)
def write_test_store_log(
    store_id: str,
    payload: DeveloperTestStoreLogIn,
    db: Session = Depends(get_db),
    test_credential: str = Header(alias="X-Test-Store-Key"),
):
    store = db.query(DeveloperTestStore).filter(DeveloperTestStore.id == store_id).first()
    supplied_hash = hashlib.sha256(test_credential.encode()).hexdigest()
    if not store or not secrets.compare_digest(supplied_hash, store.credential_hash):
        raise NotFound("Test store not found")
    if store.status != "active":
        raise Forbidden("Test store is suspended")
    _check_test_store_log_rate_limit(db, store.id)
    log = DeveloperTestStoreLog(
        test_store_id=store.id,
        level=payload.level,
        message=payload.message.strip(),
    )
    db.add(log)
    db.flush()
    overflow = (
        db.query(DeveloperTestStoreLog.id)
        .filter(DeveloperTestStoreLog.test_store_id == store.id)
        .order_by(DeveloperTestStoreLog.created_at.desc())
        .offset(100)
        .all()
    )
    if overflow:
        db.query(DeveloperTestStoreLog).filter(
            DeveloperTestStoreLog.id.in_([row.id for row in overflow])
        ).delete(synchronize_session=False)
    db.commit()
    db.refresh(log)
    return log


@router.patch("/apps/{app_id}", response_model=AppOut)
def update_app(app_id: str, payload: AppUpdateIn, user: CurrentDeveloper, db: Session = Depends(get_db)):
    app = _owned_app(db, user, app_id)
    if app.status == "approved":
        raise ValidationError("Approved apps cannot be edited; contact support for a new review")
    data = payload.model_dump(exclude_unset=True)
    for field, value in data.items():
        if isinstance(value, str):
            value = value.strip()
        setattr(app, field, value)
    audit.record(db, user, "app.updated", "app", app.id, {"fields": sorted(data)})
    db.commit()
    return AppOut.model_validate(app)


@router.post("/apps/{app_id}/submit", response_model=AppOut)
def submit_app(app_id: str, user: CurrentDeveloper, db: Session = Depends(get_db)):
    app = _owned_app(db, user, app_id)
    if app.status not in ("draft", "rejected"):
        raise ValidationError("Only draft or rejected apps can be submitted")
    if not app.scopes:
        raise ValidationError("Choose at least one permission scope before submitting")
    app.status = "pending"
    app.rejection_reason = ""
    notify_admins(
        db,
        "app.submitted",
        "New app submitted for review",
        f"{app.name} by {user.name} is waiting for approval.",
        f"/admin/apps?app={app.id}",
    )
    audit.record(db, user, "app.submitted", "app", app.id)
    db.commit()
    return AppOut.model_validate(app)


@router.get("/apps/{app_id}/oauth-clients", response_model=list[OAuthClientOut])
def list_oauth_clients(app_id: str, user: CurrentDeveloper, db: Session = Depends(get_db)):
    _owned_app(db, user, app_id)
    rows = db.query(OAuthClient).filter(OAuthClient.app_id == app_id).all()
    return [
        OAuthClientOut(client_id=r.client_id, redirect_uris=r.redirect_uris or [], scopes=r.scopes or [])
        for r in rows
    ]


@router.post("/apps/{app_id}/oauth-clients", response_model=OAuthClientOut, status_code=201)
def create_oauth_client(
    app_id: str, payload: OAuthClientCreateIn, user: CurrentDeveloper, db: Session = Depends(get_db)
):
    app = _owned_app(db, user, app_id)
    if app.status != "approved":
        raise ValidationError("OAuth clients can be created after the app is approved")
    client_id = "mwc_" + secrets.token_hex(12)
    client_secret = "mws_" + secrets.token_urlsafe(32)
    db.add(
        OAuthClient(
            app_id=app.id,
            client_id=client_id,
            client_secret_hash=hashlib.sha256(client_secret.encode()).hexdigest(),
            redirect_uris=payload.redirect_uris,
            scopes=payload.scopes or app.scopes,
        )
    )
    audit.record(db, user, "oauth_client.created", "app", app.id, {"client_id": client_id})
    db.commit()
    return OAuthClientOut(
        client_id=client_id,
        client_secret=client_secret,
        redirect_uris=payload.redirect_uris,
        scopes=payload.scopes or app.scopes,
    )


@router.get("/apps/{app_id}/installations")
def app_installations(app_id: str, user: CurrentDeveloper, db: Session = Depends(get_db)):
    _owned_app(db, user, app_id)
    rows = db.query(AppInstallation).filter(AppInstallation.app_id == app_id).all()
    return {
        "count": len([r for r in rows if r.status == "active"]),
        "installations": [
            {"seller_id": r.seller_id, "status": r.status, "scopes": r.scopes, "installed_at": r.installed_at}
            for r in rows
        ],
    }
