import csv
import io
import math
from datetime import date, datetime, time, timedelta, timezone
from typing import Literal

from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import Response, StreamingResponse
from sqlalchemy import case, func, or_
from sqlalchemy.orm import Session, aliased

from app.core.db import get_db
from app.core.deps import CurrentAdmin
from app.core.errors import NotFound, ValidationError
from app.core.utils import mask_email, mask_phone, paginate, unique_slug, utcnow
from app.models import (
    App,
    AppInstallation,
    AuditLog,
    BrandAccount,
    BrandCampaign,
    Category,
    CreatorComment,
    CreatorContentReport,
    CreatorModerationAppeal,
    CreatorPost,
    CreatorProfile,
    CustomerActivity,
    Enquiry,
    EnquiryEvent,
    EnquiryItem,
    EnquiryMessage,
    CreatorPost,
    ExternalCheckoutReferral,
    IntegrationConnection,
    IntegrationLead,
    IntegrationProductMap,
    Order,
    OrderEvent,
    OrderItem,
    Product,
    Quotation,
    QuotationItem,
    Report,
    Seller,
    SellerWebsite,
    TrustRecord,
    User,
    VerificationRequest,
    WarrantyRegistration,
)
from app.schemas.models import (
    AdminStatsOut,
    AppOut,
    AppReviewIn,
    BrandAccountReviewIn,
    CampaignReviewIn,
    CategoryCreateIn,
    CategoryOut,
    CategoryUpdateIn,
    AdminCustomerAssignIn,
    AdminCustomerActivityIn,
    AdminCustomerUpdateIn,
    AdminLeadUpdateIn,
    CreatorModerationDecisionIn,
    CreatorPostReviewIn,
    MessageOut,
    Page,
    ProductModerateIn,
    ProductSponsorIn,
    SellerPlanIn,
    ReportOut,
    ReportResolveIn,
    SellerStatusIn,
    TrustRecordOut,
    UserOut,
    VerificationDecisionIn,
    VerificationOut,
)
from app.services import audit
from app.services.notifications import notify
from app.services.trust_engine import record_seller_verification
from app.services.verification_documents import (
    verification_document_response,
    verification_output,
)

router = APIRouter(prefix="/admin", tags=["admin"])


@router.get("/creator-posts")
def creator_posts(
    _admin: CurrentAdmin,
    db: Session = Depends(get_db),
    status: str = Query(default="pending_review", pattern="^(pending_review|approved|rejected)$"),
):
    rows = (
        db.query(CreatorPost, CreatorProfile)
        .join(CreatorProfile, CreatorProfile.id == CreatorPost.creator_id)
        .filter(CreatorPost.status == status)
        .order_by(CreatorPost.created_at.asc())
        .all()
    )
    return [{
        "id": post.id,
        "creator_id": profile.id,
        "creator_name": profile.display_name,
        "content_type": post.content_type,
        "media_url": (
            f"/api/v1/admin/creator-posts/{post.id}/media"
            if post.media_storage_key else post.media_url
        ),
        "caption": post.caption,
        "status": post.status,
        "moderation_note": post.moderation_note,
        "expires_at": post.expires_at,
        "created_at": post.created_at,
    } for post, profile in rows]


@router.post("/creator-posts/{post_id}/review")
def review_creator_post(
    post_id: str,
    payload: CreatorPostReviewIn,
    admin: CurrentAdmin,
    db: Session = Depends(get_db),
):
    post = db.get(CreatorPost, post_id)
    if not post:
        raise NotFound("Creator post not found")
    if post.status != "pending_review":
        raise ValidationError("This creator post has already been reviewed")
    post.status = "approved" if payload.action == "approve" else "rejected"
    if post.status == "approved" and post.content_type == "story":
        post.expires_at = utcnow() + timedelta(hours=24)
    post.moderation_note = payload.note.strip()
    post.reviewed_by = admin.id
    post.reviewed_at = utcnow()
    audit.record(
        db, admin, "admin.creator_post_reviewed", "creator_post", post.id,
        {"action": payload.action},
    )
    db.commit()
    return {"id": post.id, "status": post.status, "moderation_note": post.moderation_note}


@router.get("/creator-comments")
def creator_comments(
    _admin: CurrentAdmin,
    db: Session = Depends(get_db),
    status: str = Query(default="pending_review", pattern="^(pending_review|approved|rejected)$"),
):
    rows = (
        db.query(CreatorComment, CreatorPost, CreatorProfile)
        .join(CreatorPost, CreatorPost.id == CreatorComment.post_id)
        .join(CreatorProfile, CreatorProfile.id == CreatorPost.creator_id)
        .filter(CreatorComment.status == status)
        .order_by(CreatorComment.created_at.asc())
        .limit(200)
        .all()
    )
    return [{
        "id": comment.id,
        "post_id": post.id,
        "creator_name": profile.display_name,
        "media_url": (
            f"/api/v1/admin/creator-posts/{post.id}/media"
            if post.media_storage_key else post.media_url
        ),
        "body": comment.body,
        "status": comment.status,
        "created_at": comment.created_at,
    } for comment, post, profile in rows]


@router.post("/creator-comments/{comment_id}/review")
def review_creator_comment(
    comment_id: str,
    payload: CreatorPostReviewIn,
    admin: CurrentAdmin,
    db: Session = Depends(get_db),
):
    comment = db.get(CreatorComment, comment_id)
    if not comment:
        raise NotFound("Creator comment not found")
    if comment.status != "pending_review":
        raise ValidationError("This creator comment has already been reviewed")
    comment.status = "approved" if payload.action == "approve" else "rejected"
    comment.moderation_note = payload.note.strip()
    comment.reviewed_by = admin.id
    comment.reviewed_at = utcnow()
    audit.record(db, admin, "admin.creator_comment_reviewed", "creator_comment", comment.id, {
        "action": payload.action,
    })
    db.commit()
    return {"id": comment.id, "status": comment.status}


@router.get("/creator-reports")
def creator_reports(
    _admin: CurrentAdmin,
    db: Session = Depends(get_db),
    status: str = Query(default="open", pattern="^(open|resolved|dismissed)$"),
):
    rows = (
        db.query(CreatorContentReport, CreatorPost, CreatorProfile)
        .join(CreatorPost, CreatorPost.id == CreatorContentReport.post_id)
        .join(CreatorProfile, CreatorProfile.id == CreatorPost.creator_id)
        .filter(CreatorContentReport.status == status)
        .order_by(CreatorContentReport.created_at.asc())
        .limit(200)
        .all()
    )
    return [{
        "id": report.id,
        "post_id": post.id,
        "creator_name": profile.display_name,
        "media_url": (
            f"/api/v1/admin/creator-posts/{post.id}/media"
            if post.media_storage_key else post.media_url
        ),
        "reason": report.reason,
        "details": report.details,
        "status": report.status,
        "created_at": report.created_at,
    } for report, post, profile in rows]


@router.post("/creator-reports/{report_id}/review")
def review_creator_report(
    report_id: str,
    payload: CreatorModerationDecisionIn,
    admin: CurrentAdmin,
    db: Session = Depends(get_db),
):
    report = db.get(CreatorContentReport, report_id)
    if not report:
        raise NotFound("Creator content report not found")
    if report.status != "open":
        raise ValidationError("This report has already been reviewed")
    if payload.action == "restore":
        raise ValidationError("Reports can only be upheld or dismissed")
    report.status = "resolved" if payload.action == "uphold" else "dismissed"
    report.resolution_note = payload.note.strip()
    report.resolved_by = admin.id
    report.resolved_at = utcnow()
    if payload.action == "uphold":
        post = db.get(CreatorPost, report.post_id)
        if post and post.status == "approved":
            post.status = "rejected"
            post.moderation_note = payload.note.strip()
            post.reviewed_by = admin.id
            post.reviewed_at = utcnow()
    audit.record(db, admin, "admin.creator_report_reviewed", "creator_content_report", report.id, {
        "action": payload.action,
    })
    db.commit()
    return {"id": report.id, "status": report.status}


@router.get("/creator-appeals")
def creator_appeals(
    _admin: CurrentAdmin,
    db: Session = Depends(get_db),
    status: str = Query(default="pending", pattern="^(pending|upheld|restored)$"),
):
    rows = (
        db.query(CreatorModerationAppeal, CreatorPost, CreatorProfile)
        .join(CreatorPost, CreatorPost.id == CreatorModerationAppeal.post_id)
        .join(CreatorProfile, CreatorProfile.id == CreatorModerationAppeal.creator_id)
        .filter(CreatorModerationAppeal.status == status)
        .order_by(CreatorModerationAppeal.created_at.asc())
        .limit(200)
        .all()
    )
    return [{
        "id": appeal.id,
        "post_id": post.id,
        "creator_name": profile.display_name,
        "media_url": (
            f"/api/v1/admin/creator-posts/{post.id}/media"
            if post.media_storage_key else post.media_url
        ),
        "message": appeal.message,
        "status": appeal.status,
        "created_at": appeal.created_at,
    } for appeal, post, profile in rows]


@router.post("/creator-appeals/{appeal_id}/review")
def review_creator_appeal(
    appeal_id: str,
    payload: CreatorModerationDecisionIn,
    admin: CurrentAdmin,
    db: Session = Depends(get_db),
):
    appeal = db.get(CreatorModerationAppeal, appeal_id)
    if not appeal:
        raise NotFound("Creator appeal not found")
    if appeal.status != "pending":
        raise ValidationError("This appeal has already been reviewed")
    if payload.action == "dismiss":
        raise ValidationError("Appeals can only be upheld or restored")
    appeal.status = "restored" if payload.action == "restore" else "upheld"
    appeal.resolution_note = payload.note.strip()
    appeal.resolved_by = admin.id
    appeal.resolved_at = utcnow()
    if payload.action == "restore":
        post = db.get(CreatorPost, appeal.post_id)
        if post and post.status == "rejected":
            post.status = "approved"
            if post.content_type == "story":
                post.expires_at = utcnow() + timedelta(hours=24)
            post.moderation_note = payload.note.strip()
            post.reviewed_by = admin.id
            post.reviewed_at = utcnow()
    audit.record(db, admin, "admin.creator_appeal_reviewed", "creator_moderation_appeal", appeal.id, {
        "action": payload.action,
    })
    db.commit()
    return {"id": appeal.id, "status": appeal.status}


@router.get("/campaigns", response_model=Page[dict])
def campaigns(
    _admin: CurrentAdmin,
    db: Session = Depends(get_db),
    status: str | None = Query(default=None, max_length=30),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=1, le=100),
):
    query = db.query(BrandCampaign)
    if status:
        query = query.filter(BrandCampaign.status == status)
    query = query.order_by(BrandCampaign.created_at.desc())
    rows, total = paginate(query, page, page_size)
    items = []
    for campaign in rows:
        seller = db.get(Seller, campaign.seller_id)
        brand = db.get(BrandAccount, campaign.brand_account_id) if campaign.brand_account_id else None
        product = db.get(Product, campaign.product_id) if campaign.product_id else None
        items.append({
            "id": campaign.id,
            "brand_account_id": campaign.brand_account_id,
            "seller_id": campaign.seller_id,
            "business_name": seller.business_name if seller else (brand.name if brand else ""),
            "product_name": product.name if product else "",
            "title": campaign.title,
            "brief": campaign.brief,
            "objective": campaign.objective,
            "placements": campaign.placements or [],
            "target_city": campaign.target_city,
            "target_category": campaign.target_category,
            "budget_paise": campaign.budget_paise,
            "starts_at": campaign.starts_at,
            "ends_at": campaign.ends_at,
            "status": campaign.status,
            "review_note": campaign.review_note,
            "created_at": campaign.created_at,
        })
    return Page[dict](
        items=items, total=total, page=page, page_size=page_size,
        pages=max(1, math.ceil(total / page_size)),
    )


@router.get("/brands", response_model=Page[dict])
def brands(
    _admin: CurrentAdmin,
    db: Session = Depends(get_db),
    verification_status: str | None = Query(default=None, max_length=20),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=1, le=100),
):
    query = db.query(BrandAccount)
    if verification_status:
        query = query.filter(BrandAccount.verification_status == verification_status)
    query = query.order_by(BrandAccount.created_at.desc())
    rows, total = paginate(query, page, page_size)
    items = []
    for brand in rows:
        owner = db.get(User, brand.owner_user_id)
        items.append({
            "id": brand.id,
            "name": brand.name,
            "business_type": brand.business_type,
            "website_url": brand.website_url,
            "city": brand.city,
            "registration_reference": brand.registration_reference,
            "seller_id": brand.seller_id,
            "owner_email": owner.email if owner else "",
            "verification_status": brand.verification_status,
            "verification_note": brand.verification_note,
            "created_at": brand.created_at,
        })
    return Page[dict](
        items=items, total=total, page=page, page_size=page_size,
        pages=max(1, math.ceil(total / page_size)),
    )


@router.post("/brands/{brand_account_id}/review", response_model=MessageOut)
def review_brand(
    brand_account_id: str,
    payload: BrandAccountReviewIn,
    admin: CurrentAdmin,
    db: Session = Depends(get_db),
):
    brand = db.get(BrandAccount, brand_account_id)
    if not brand:
        raise NotFound("Brand account not found")
    if brand.verification_status not in ("pending", "rejected"):
        raise ValidationError("Only pending or rejected brand accounts can be reviewed")
    if payload.action == "reject" and not payload.note.strip():
        raise ValidationError("A rejection reason is required")
    if payload.action == "verify":
        if brand.seller_id:
            seller = db.get(Seller, brand.seller_id)
            if not seller or seller.verification_status != "verified":
                raise ValidationError("Complete Seller verification before enabling Brand advertising")
        elif not brand.registration_reference.strip():
            raise ValidationError("A business registration reference is required before verification")
    brand.verification_status = "verified" if payload.action == "verify" else "rejected"
    brand.verification_note = payload.note.strip()
    brand.verified_by = admin.id if payload.action == "verify" else None
    brand.verified_at = utcnow() if payload.action == "verify" else None
    audit.record(db, admin, f"brand.{brand.verification_status}", "brand_account", brand.id, {
        "note": payload.note.strip(),
    })
    db.commit()
    return MessageOut(message=f"Brand {brand.verification_status}")


@router.post("/campaigns/{campaign_id}/review", response_model=MessageOut)
def review_campaign(
    campaign_id: str,
    payload: CampaignReviewIn,
    admin: CurrentAdmin,
    db: Session = Depends(get_db),
):
    campaign = db.get(BrandCampaign, campaign_id)
    if not campaign:
        raise NotFound("Campaign not found")
    if campaign.status != "pending_review":
        raise ValidationError("Only campaigns pending review can be decided")
    if payload.action == "reject" and not payload.note.strip():
        raise ValidationError("A rejection reason is required")
    campaign.status = "approved" if payload.action == "approve" else "rejected"
    campaign.review_note = payload.note.strip()
    campaign.reviewed_by = admin.id
    campaign.reviewed_at = utcnow()
    audit.record(db, admin, f"campaign.{campaign.status}", "brand_campaign", campaign.id, {
        "note": payload.note.strip(),
    })
    db.commit()
    return MessageOut(message=f"Campaign {campaign.status}")


@router.get("/stats", response_model=AdminStatsOut)
def stats(_admin: CurrentAdmin, db: Session = Depends(get_db)):
    now = datetime.now(timezone.utc)
    last_week = now - timedelta(days=7)
    confirmed_statuses = ("confirmed", "shipped", "delivered")
    website_orders = db.query(Order).filter(Order.source == "website")
    external_referrals = db.query(ExternalCheckoutReferral)
    return AdminStatsOut(
        users=db.query(User).count(),
        sellers=db.query(Seller).count(),
        verified_sellers=db.query(Seller).filter(Seller.verification_status == "verified").count(),
        products=db.query(Product).count(),
        active_products=db.query(Product).filter(Product.status == "active").count(),
        checkout_products=db.query(Product)
        .filter(
            Product.seller_id.in_(
                db.query(SellerWebsite.seller_id).filter(
                    SellerWebsite.status == "published",
                    SellerWebsite.accept_orders.is_(True),
                )
            )
        )
        .count(),
        enquiries=db.query(Enquiry).count(),
        enquiries_last_7_days=db.query(Enquiry).filter(Enquiry.created_at >= last_week).count(),
        website_orders=website_orders.count(),
        website_orders_last_7_days=website_orders.filter(Order.placed_at >= last_week).count(),
        website_gmv_paise=int(
            website_orders.filter(Order.status != "cancelled")
            .with_entities(func.coalesce(func.sum(Order.total_paise), 0))
            .scalar()
        ),
        external_referrals=external_referrals.count(),
        external_referrals_last_7_days=external_referrals.filter(
            ExternalCheckoutReferral.created_at >= last_week
        ).count(),
        external_confirmed=external_referrals.filter(
            ExternalCheckoutReferral.status.in_(confirmed_statuses)
        ).count(),
        external_gmv_paise=int(
            external_referrals.filter(ExternalCheckoutReferral.status.in_(confirmed_statuses))
            .with_entities(func.coalesce(func.sum(ExternalCheckoutReferral.total_paise), 0))
            .scalar()
        ),
        external_failed=external_referrals.filter(
            ExternalCheckoutReferral.status.in_(("failed", "cancelled", "expired"))
        ).count(),
        open_reports=db.query(Report).filter(Report.status == "open").count(),
        pending_verifications=db.query(VerificationRequest).filter(VerificationRequest.status == "pending").count(),
        under_review_products=db.query(Product).filter(Product.status == "under_review").count(),
        apps=db.query(App).count(),
        pending_apps=db.query(App).filter(App.status == "pending").count(),
    )


@router.get("/categories", response_model=list[CategoryOut])
def categories(_admin: CurrentAdmin, db: Session = Depends(get_db)):
    rows = db.query(Category).order_by(Category.sort_order, Category.name).all()
    return [CategoryOut.model_validate(c) for c in rows]


@router.post("/categories", response_model=CategoryOut, status_code=201)
def create_category(payload: CategoryCreateIn, admin: CurrentAdmin, db: Session = Depends(get_db)):
    category = Category(
        name=payload.name.strip(),
        slug=unique_slug(db, Category, payload.name),
        description=payload.description.strip(),
        icon=payload.icon.strip(),
        parent_id=payload.parent_id,
        sort_order=payload.sort_order,
    )
    db.add(category)
    audit.record(db, admin, "admin.category_created", "category", category.id, {"name": category.name})
    db.commit()
    db.refresh(category)
    return CategoryOut.model_validate(category)


@router.patch("/categories/{category_id}", response_model=CategoryOut)
def update_category(
    category_id: str, payload: CategoryUpdateIn, admin: CurrentAdmin, db: Session = Depends(get_db)
):
    category = db.get(Category, category_id)
    if not category:
        raise NotFound("Category not found")
    data = payload.model_dump(exclude_unset=True)
    if "name" in data and data["name"]:
        name = data["name"].strip()
        if name != category.name:
            category.name = name
            category.slug = unique_slug(db, Category, name, exclude_id=category.id)
    for field in ("description", "icon", "parent_id", "sort_order", "is_active"):
        if field in data:
            setattr(category, field, data[field])
    audit.record(db, admin, "admin.category_updated", "category", category.id, {"fields": sorted(data)})
    db.commit()
    db.refresh(category)
    return CategoryOut.model_validate(category)


@router.delete("/categories/{category_id}", response_model=MessageOut)
def deactivate_category(category_id: str, admin: CurrentAdmin, db: Session = Depends(get_db)):
    category = db.get(Category, category_id)
    if not category:
        raise NotFound("Category not found")
    category.is_active = False
    audit.record(db, admin, "admin.category_deactivated", "category", category.id)
    db.commit()
    return MessageOut(message="Category deactivated")


@router.get("/users", response_model=Page[dict])
def users(
    _admin: CurrentAdmin,
    db: Session = Depends(get_db),
    q: str | None = Query(default=None, max_length=120),
    role: str | None = Query(default=None, max_length=20),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=1, le=100),
):
    query = db.query(User)
    if q:
        like = f"%{q.strip()}%"
        query = query.filter(or_(User.email.ilike(like), User.name.ilike(like), User.phone.ilike(like)))
    if role:
        query = query.filter(User.role == role)
    query = query.order_by(User.created_at.desc())
    rows, total = paginate(query, page, page_size)
    pages = max(1, math.ceil(total / page_size))
    items = []
    for user in rows:
        seller = db.query(Seller).filter(Seller.user_id == user.id).first()
        items.append(
            {
                "id": user.id,
                "email": user.email,
                "name": user.name,
                "phone": user.phone,
                "role": user.role,
                "is_active": user.is_active,
                "created_at": user.created_at,
                "business_name": seller.business_name if seller else "",
                "seller_status": seller.status if seller else "",
            }
        )
    return Page[dict](items=items, total=total, page=page, page_size=page_size, pages=pages)


def _customer_rollup(db: Session):
    enquiry_count = (
        db.query(func.count(Enquiry.id))
        .filter(Enquiry.customer_id == User.id)
        .correlate(User)
        .scalar_subquery()
    )
    order_count = (
        db.query(func.count(Order.id))
        .filter(Order.customer_user_id == User.id)
        .correlate(User)
        .scalar_subquery()
    )
    latest_enquiry = (
        db.query(func.max(Enquiry.created_at))
        .filter(Enquiry.customer_id == User.id)
        .correlate(User)
        .scalar_subquery()
    )
    latest_order = (
        db.query(func.max(Order.placed_at))
        .filter(Order.customer_user_id == User.id)
        .correlate(User)
        .scalar_subquery()
    )
    latest_crm_activity = (
        db.query(func.max(CustomerActivity.created_at))
        .filter(CustomerActivity.customer_user_id == User.id)
        .correlate(User)
        .scalar_subquery()
    )
    last_activity = func.coalesce(User.last_login_at, User.created_at)
    for activity_at in (latest_enquiry, latest_order, latest_crm_activity):
        last_activity = case(
            (activity_at.is_not(None) & (activity_at > last_activity), activity_at),
            else_=last_activity,
        )

    first_enquiry_source = (
        db.query(Enquiry.source)
        .filter(Enquiry.customer_id == User.id, Enquiry.source != "")
        .order_by(Enquiry.created_at.asc())
        .limit(1)
        .correlate(User)
        .scalar_subquery()
    )
    first_order_source = (
        db.query(Order.source)
        .filter(Order.customer_user_id == User.id, Order.source != "")
        .order_by(Order.placed_at.asc())
        .limit(1)
        .correlate(User)
        .scalar_subquery()
    )
    source = func.coalesce(
        func.nullif(first_enquiry_source, ""),
        func.nullif(first_order_source, ""),
        "unknown",
    )
    latest_order_city = (
        db.query(Order.shipping_city)
        .filter(Order.customer_user_id == User.id, Order.shipping_city != "")
        .order_by(Order.placed_at.desc())
        .limit(1)
        .correlate(User)
        .scalar_subquery()
    )
    latest_enquiry_city = (
        db.query(Enquiry.delivery_city)
        .filter(Enquiry.customer_id == User.id, Enquiry.delivery_city != "")
        .order_by(Enquiry.created_at.desc())
        .limit(1)
        .correlate(User)
        .scalar_subquery()
    )
    latest_order_state = (
        db.query(Order.shipping_state)
        .filter(Order.customer_user_id == User.id, Order.shipping_state != "")
        .order_by(Order.placed_at.desc())
        .limit(1)
        .correlate(User)
        .scalar_subquery()
    )
    city = func.coalesce(latest_order_city, latest_enquiry_city, "")
    return {
        "enquiry_count": enquiry_count,
        "order_count": order_count,
        "last_activity": last_activity,
        "source": source,
        "city": city,
        "state": func.coalesce(latest_order_state, ""),
    }


def _customer_list_query(
    db: Session,
    *,
    q: str | None,
    status: str | None,
    source: str | None,
    city: str | None,
    state: str | None,
    date_from: date | None,
    date_to: date | None,
):
    if date_from and date_to and date_from > date_to:
        raise ValidationError("date_from must be on or before date_to.")
    rollup = _customer_rollup(db)
    duplicate_user = aliased(User)
    duplicate_count = (
        db.query(func.count(duplicate_user.id))
        .filter(
            duplicate_user.role == "customer",
            duplicate_user.id != User.id,
            duplicate_user.phone == User.phone,
            User.phone != "",
        )
        .correlate(User)
        .scalar_subquery()
    )
    query = db.query(
        User,
        rollup["enquiry_count"].label("enquiry_count"),
        rollup["order_count"].label("order_count"),
        rollup["last_activity"].label("last_activity"),
        rollup["source"].label("source"),
        rollup["city"].label("city"),
        rollup["state"].label("state"),
        duplicate_count.label("possible_duplicate_count"),
    ).filter(User.role == "customer")

    if q:
        term = f"%{q.strip()}%"
        query = query.filter(
            or_(
                User.id.ilike(term),
                User.name.ilike(term),
                User.email.ilike(term),
                User.phone.ilike(term),
            )
        )
    if status:
        active_since = utcnow() - timedelta(days=30)
        engagement_status = case(
            (User.is_active.is_(False), "suspended"),
            (rollup["last_activity"] >= active_since, "active"),
            else_="inactive",
        )
        query = query.filter(engagement_status == status)
    if source:
        if source == "unknown":
            has_enquiry_source = db.query(Enquiry.id).filter(
                Enquiry.customer_id == User.id, Enquiry.source != ""
            ).exists()
            has_order_source = db.query(Order.id).filter(
                Order.customer_user_id == User.id, Order.source != ""
            ).exists()
            query = query.filter(~has_enquiry_source, ~has_order_source)
        else:
            query = query.filter(rollup["source"] == source)
    if city:
        city_like = f"%{city.strip()}%"
        has_city = db.query(Enquiry.id).filter(
            Enquiry.customer_id == User.id,
            Enquiry.delivery_city.ilike(city_like),
        ).exists() | db.query(Order.id).filter(
            Order.customer_user_id == User.id,
            Order.shipping_city.ilike(city_like),
        ).exists()
        query = query.filter(has_city)
    if state:
        state_like = f"%{state.strip()}%"
        has_state = db.query(Order.id).filter(
            Order.customer_user_id == User.id,
            Order.shipping_state.ilike(state_like),
        ).exists()
        query = query.filter(has_state)
    if date_from:
        query = query.filter(
            User.created_at >= datetime.combine(date_from, time.min, tzinfo=timezone.utc)
        )
    if date_to:
        query = query.filter(
            User.created_at
            < datetime.combine(date_to + timedelta(days=1), time.min, tzinfo=timezone.utc)
        )
    return query.order_by(User.created_at.desc(), User.id), rollup


def _csv_safe(value: str) -> str:
    if value.startswith(("=", "+", "-", "@", "\t", "\r")):
        return "'" + value
    return value


def _as_utc(value: datetime) -> datetime:
    return value.replace(tzinfo=timezone.utc) if value.tzinfo is None else value.astimezone(timezone.utc)


@router.get("/customers/metrics")
def customer_metrics(_admin: CurrentAdmin, db: Session = Depends(get_db)):
    now = utcnow()
    today_start = datetime.combine(now.date(), time.min, tzinfo=timezone.utc)
    week_start = now - timedelta(days=7)
    month_start = datetime(now.year, now.month, 1, tzinfo=timezone.utc)
    customer_query = db.query(User).filter(User.role == "customer")
    recent_activity = or_(
        User.last_login_at >= now - timedelta(days=30),
        db.query(Enquiry.id)
        .filter(
            Enquiry.customer_id == User.id,
            Enquiry.created_at >= now - timedelta(days=30),
        )
        .exists(),
        db.query(Order.id)
        .filter(
            Order.customer_user_id == User.id,
            Order.placed_at >= now - timedelta(days=30),
        )
        .exists(),
        db.query(CustomerActivity.id)
        .filter(
            CustomerActivity.customer_user_id == User.id,
            CustomerActivity.created_at >= now - timedelta(days=30),
        )
        .exists(),
    )
    total = customer_query.count()
    active = customer_query.filter(User.is_active.is_(True), recent_activity).count()
    inactive = customer_query.filter(User.is_active.is_(True), ~recent_activity).count()
    repeat_customers = (
        db.query(Order.customer_user_id)
        .filter(Order.customer_user_id.is_not(None))
        .group_by(Order.customer_user_id)
        .having(func.count(Order.id) >= 2)
        .count()
    )
    open_statuses = (
        "new",
        "contact_pending",
        "contacted",
        "interested",
        "quotation_received",
        "negotiation",
    )
    return {
        "total_customers": total,
        "new_today": customer_query.filter(User.created_at >= today_start).count(),
        "new_this_week": customer_query.filter(User.created_at >= week_start).count(),
        "new_this_month": customer_query.filter(User.created_at >= month_start).count(),
        "active_customers_30d": active,
        "inactive_customers_30d": inactive,
        "suspended_customers": customer_query.filter(User.is_active.is_(False)).count(),
        "verified_customers": None,
        "verification_available": False,
        "total_enquiries": db.query(func.count(Enquiry.id))
        .join(User, User.id == Enquiry.customer_id)
        .filter(User.role == "customer")
        .scalar()
        or 0,
        "open_leads": db.query(func.count(Enquiry.id))
        .filter(Enquiry.admin_lead_status.in_(open_statuses))
        .scalar()
        or 0,
        "converted_leads": db.query(func.count(Enquiry.id))
        .filter(Enquiry.admin_lead_status == "converted")
        .scalar()
        or 0,
        "repeat_customers": repeat_customers,
        "active_definition": "At least one login, enquiry, order, or CRM activity in the last 30 days.",
        "verified_definition": "Unavailable: customer email/mobile verification fields are not implemented.",
    }


@router.get("/customers/export.csv")
def export_customers(
    admin: CurrentAdmin,
    request: Request,
    db: Session = Depends(get_db),
    q: str | None = Query(default=None, max_length=120),
    status: str | None = Query(default=None, pattern="^(active|inactive|suspended)$"),
    source: str | None = Query(default=None, max_length=40),
    city: str | None = Query(default=None, max_length=80),
    state: str | None = Query(default=None, max_length=80),
    date_from: date | None = None,
    date_to: date | None = None,
):
    query, rollup = _customer_list_query(
        db,
        q=q,
        status=status,
        source=source,
        city=city,
        state=state,
        date_from=date_from,
        date_to=date_to,
    )
    total = query.order_by(None).count()
    if total > 10000:
        raise ValidationError("Narrow the filters to export no more than 10,000 customers.")
    audit.record(
        db,
        admin,
        "admin.customer_exported",
        "customer",
        "",
        {"row_count": total, "filters": {"status": status, "source": source, "city": city, "state": state}},
        request.client.host if request.client else "",
    )
    db.commit()
    rows = query.all()
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(
        [
            "customer_id",
            "name",
            "email",
            "mobile",
            "account_status",
            "registered_at",
            "source",
            "city",
            "state",
            "enquiries",
            "orders",
        ]
    )
    for user, enquiry_count, order_count, _last_activity, acquisition, customer_city, customer_state, _duplicates in rows:
        writer.writerow(
            [
                user.id,
                _csv_safe(user.name),
                _csv_safe(user.email),
                _csv_safe(user.phone),
                "active" if user.is_active else "suspended",
                user.created_at.isoformat(),
                _csv_safe(acquisition),
                _csv_safe(customer_city),
                _csv_safe(customer_state),
                enquiry_count,
                order_count,
            ]
        )
    content = output.getvalue()
    output.close()
    return StreamingResponse(
        iter([content]),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": 'attachment; filename="minuteway-customers.csv"'},
    )


@router.get("/customers", response_model=Page[dict])
def admin_customers(
    admin: CurrentAdmin,
    request: Request,
    db: Session = Depends(get_db),
    q: str | None = Query(default=None, max_length=120),
    status: str | None = Query(default=None, pattern="^(active|inactive|suspended)$"),
    source: str | None = Query(default=None, max_length=40),
    city: str | None = Query(default=None, max_length=80),
    state: str | None = Query(default=None, max_length=80),
    date_from: date | None = None,
    date_to: date | None = None,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=1, le=100),
):
    query, _rollup = _customer_list_query(
        db,
        q=q,
        status=status,
        source=source,
        city=city,
        state=state,
        date_from=date_from,
        date_to=date_to,
    )
    rows, total = paginate(query, page, page_size)
    audit.record(
        db,
        admin,
        "admin.customer_list_viewed",
        "customer",
        "",
        {"page": page, "page_size": page_size, "result_count": len(rows)},
        request.client.host if request.client else "",
    )
    db.commit()
    pages = max(1, math.ceil(total / page_size))
    items = []
    for user, enquiry_count, order_count, last_activity, source_value, city_value, state_value, duplicates in rows:
        items.append(
            {
                "id": user.id,
                "name": user.name,
                "email": mask_email(user.email),
                "phone": mask_phone(user.phone),
                "account_status": "active" if user.is_active else "suspended",
                "engagement_status": (
                    "suspended"
                    if not user.is_active
                    else (
                        "active"
                        if _as_utc(last_activity) >= utcnow() - timedelta(days=30)
                        else "inactive"
                    )
                ),
                "created_at": user.created_at,
                "last_activity_at": last_activity,
                "source": source_value,
                "city": city_value,
                "state": state_value,
                "enquiry_count": enquiry_count,
                "order_count": order_count,
                "possible_duplicate_count": duplicates,
            }
        )
    return Page[dict](items=items, total=total, page=page, page_size=page_size, pages=pages)


def _admin_customer(db: Session, customer_id: str) -> User:
    customer = db.get(User, customer_id)
    if not customer or customer.role != "customer":
        raise NotFound("Customer not found")
    return customer


def _validate_admin_assignee(db: Session, assigned_admin_id: str | None) -> User | None:
    if assigned_admin_id is None:
        return None
    assignee = db.get(User, assigned_admin_id)
    if not assignee or assignee.role != "admin" or not assignee.is_active:
        raise ValidationError("Assigned staff member must be an active admin.")
    return assignee


@router.get("/staff")
def admin_staff(_admin: CurrentAdmin, db: Session = Depends(get_db)):
    return [
        {"id": user.id, "name": user.name}
        for user in db.query(User)
        .filter(User.role == "admin", User.is_active.is_(True))
        .order_by(User.name.asc())
        .all()
    ]


@router.get("/customers/{customer_id}")
def customer_360(
    customer_id: str,
    admin: CurrentAdmin,
    request: Request,
    db: Session = Depends(get_db),
):
    customer = _admin_customer(db, customer_id)
    audit.record(
        db,
        admin,
        "admin.customer_profile_viewed",
        "user",
        customer.id,
        {},
        request.client.host if request.client else "",
    )
    db.commit()

    enquiry_rows = (
        db.query(Enquiry, Seller)
        .join(Seller, Seller.id == Enquiry.seller_id)
        .filter(Enquiry.customer_id == customer.id)
        .order_by(Enquiry.created_at.desc())
        .all()
    )
    enquiry_ids = [row.id for row, _seller in enquiry_rows]
    enquiry_items: dict[str, list[dict]] = {enquiry_id: [] for enquiry_id in enquiry_ids}
    for item in db.query(EnquiryItem).filter(EnquiryItem.enquiry_id.in_(enquiry_ids)).all() if enquiry_ids else []:
        enquiry_items[item.enquiry_id].append(
            {
                "product_id": item.product_id,
                "product_name": item.product_name,
                "quantity": item.quantity,
                "unit": item.unit,
            }
        )
    quotations: dict[str, list[dict]] = {enquiry_id: [] for enquiry_id in enquiry_ids}
    quote_rows = db.query(Quotation).filter(Quotation.enquiry_id.in_(enquiry_ids)).all() if enquiry_ids else []
    quote_ids = [quote.id for quote in quote_rows]
    quote_items: dict[str, list[dict]] = {quote_id: [] for quote_id in quote_ids}
    for item in db.query(QuotationItem).filter(QuotationItem.quotation_id.in_(quote_ids)).all() if quote_ids else []:
        quote_items[item.quotation_id].append(
            {"description": item.description, "quantity": item.quantity, "total_paise": item.line_total_paise}
        )
    for quote in quote_rows:
        quotations[quote.enquiry_id].append(
            {
                "id": quote.id,
                "status": quote.status,
                "total_paise": quote.total_paise,
                "created_at": quote.created_at,
                "items": quote_items[quote.id],
            }
        )
    messages: dict[str, list[dict]] = {enquiry_id: [] for enquiry_id in enquiry_ids}
    for message in (
        db.query(EnquiryMessage)
        .filter(EnquiryMessage.enquiry_id.in_(enquiry_ids))
        .order_by(EnquiryMessage.created_at.asc())
        .all()
        if enquiry_ids
        else []
    ):
        messages[message.enquiry_id].append(
            {
                "sender_role": message.sender_role,
                "body": message.body,
                "created_at": message.created_at,
            }
        )
    events: dict[str, list[dict]] = {enquiry_id: [] for enquiry_id in enquiry_ids}
    for event in (
        db.query(EnquiryEvent)
        .filter(EnquiryEvent.enquiry_id.in_(enquiry_ids))
        .order_by(EnquiryEvent.created_at.asc())
        .all()
        if enquiry_ids
        else []
    ):
        events[event.enquiry_id].append(
            {
                "event_type": event.event_type,
                "from_status": event.from_status,
                "to_status": event.to_status,
                "actor_role": event.actor_role,
                "created_at": event.created_at,
            }
        )
    enquiry_data = [
        {
            "id": enquiry.id,
            "number": enquiry.number,
            "seller_id": seller.id,
            "seller_name": seller.business_name,
            "status": enquiry.status,
            "lead_status": enquiry.admin_lead_status,
            "priority": enquiry.admin_priority,
            "assigned_admin_id": enquiry.admin_assigned_user_id,
            "source": enquiry.source,
            "message": enquiry.message,
            "company_name": enquiry.company_name,
            "delivery_city": enquiry.delivery_city,
            "delivery_pincode": enquiry.delivery_pincode,
            "target_price_paise": enquiry.target_price_paise,
            "needed_by": enquiry.needed_by,
            "created_at": enquiry.created_at,
            "items": enquiry_items[enquiry.id],
            "quotations": quotations[enquiry.id],
            "messages": messages[enquiry.id],
            "events": events[enquiry.id],
        }
        for enquiry, seller in enquiry_rows
    ]
    order_rows = (
        db.query(Order)
        .filter(Order.customer_user_id == customer.id)
        .order_by(Order.placed_at.desc())
        .all()
    )
    order_ids = [row.id for row in order_rows]
    items_by_order: dict[str, list[dict]] = {order_id: [] for order_id in order_ids}
    for item in db.query(OrderItem).filter(OrderItem.order_id.in_(order_ids)).all() if order_ids else []:
        items_by_order[item.order_id].append(
            {"product_id": item.product_id, "product_name": item.product_name, "quantity": item.quantity}
        )
    order_events: dict[str, list[dict]] = {order_id: [] for order_id in order_ids}
    for event in (
        db.query(OrderEvent)
        .filter(OrderEvent.order_id.in_(order_ids))
        .order_by(OrderEvent.created_at.asc())
        .all()
        if order_ids
        else []
    ):
        order_events[event.order_id].append(
            {"event_type": event.event_type, "actor_role": event.actor_role, "created_at": event.created_at}
        )
    orders = [
        {
            "id": order.id,
            "number": order.number,
            "seller_id": order.seller_id,
            "website_id": order.website_id,
            "enquiry_id": order.enquiry_id,
            "source": order.source,
            "status": order.status,
            "payment_status": order.payment_status,
            "payment_method": order.payment_method,
            "total_paise": order.total_paise,
            "placed_at": order.placed_at,
            "items": items_by_order[order.id],
            "events": order_events[order.id],
        }
        for order in order_rows
    ]
    assigned_admin = aliased(User)
    actor_admin = aliased(User)
    activities = (
        db.query(CustomerActivity, assigned_admin, actor_admin)
        .outerjoin(assigned_admin, assigned_admin.id == CustomerActivity.assigned_admin_id)
        .outerjoin(actor_admin, actor_admin.id == CustomerActivity.actor_admin_id)
        .filter(CustomerActivity.customer_user_id == customer.id)
        .order_by(CustomerActivity.created_at.desc(), CustomerActivity.id.desc())
        .limit(500)
        .all()
    )
    latest_assignment = (
        db.query(CustomerActivity)
        .filter(
            CustomerActivity.customer_user_id == customer.id,
            CustomerActivity.activity_type == "assignment",
            CustomerActivity.enquiry_id.is_(None),
        )
        .order_by(CustomerActivity.created_at.desc(), CustomerActivity.id.desc())
        .first()
    )
    rollup = _customer_rollup(db)
    _rollup_row = (
        db.query(
            rollup["source"],
            rollup["city"],
            rollup["state"],
            rollup["last_activity"],
        )
        .filter(User.id == customer.id)
        .first()
    )
    city_value = _rollup_row[1] if _rollup_row else ""
    state_value = _rollup_row[2] if _rollup_row else ""
    last_activity = _rollup_row[3] if _rollup_row else customer.created_at
    return {
        "id": customer.id,
        "name": customer.name,
        "email": customer.email,
        "phone": customer.phone,
        "role": customer.role,
        "account_type": customer.account_type,
        "account_status": "active" if customer.is_active else "suspended",
        "registered_at": customer.created_at,
        "last_login_at": customer.last_login_at,
        "last_activity_at": last_activity,
        "city": city_value,
        "state": state_value,
        "email_verified": None,
        "phone_verified": None,
        "verification_available": False,
        "profile_photo": "",
        "consent_records": [],
        "assigned_admin_id": latest_assignment.assigned_admin_id if latest_assignment else None,
        "enquiries": enquiry_data,
        "orders": orders,
        "activities": [
            {
                "id": activity.id,
                "activity_type": activity.activity_type,
                "summary": activity.summary,
                "details": activity.details,
                "enquiry_id": activity.enquiry_id,
                "order_id": activity.order_id,
                "assigned_admin_id": activity.assigned_admin_id,
                "assigned_admin_name": assigned.name if assigned else "",
                "actor_admin_id": activity.actor_admin_id,
                "actor_admin_name": actor.name if actor else "",
                "due_at": activity.due_at,
                "completed_at": activity.completed_at,
                "source": "manual",
                "created_at": activity.created_at,
            }
            for activity, assigned, actor in activities
        ],
    }


@router.patch("/customers/{customer_id}")
def update_admin_customer(
    customer_id: str,
    payload: AdminCustomerUpdateIn,
    admin: CurrentAdmin,
    db: Session = Depends(get_db),
):
    customer = _admin_customer(db, customer_id)
    changes = payload.model_dump(exclude_unset=True)
    if not changes:
        raise ValidationError("Provide at least one customer field to update.")
    changed_fields = []
    for field, value in changes.items():
        if getattr(customer, field) != value:
            setattr(customer, field, value.strip() if isinstance(value, str) else value)
            changed_fields.append(field)
    if not changed_fields:
        return {"id": customer.id, "updated": False}
    audit.record(
        db,
        admin,
        "admin.customer_updated",
        "user",
        customer.id,
        {"changed_fields": changed_fields},
    )
    db.commit()
    return {"id": customer.id, "updated": True, "changed_fields": changed_fields}


@router.post("/customers/{customer_id}/activities", status_code=201)
def create_customer_activity(
    customer_id: str,
    payload: AdminCustomerActivityIn,
    admin: CurrentAdmin,
    db: Session = Depends(get_db),
):
    customer = _admin_customer(db, customer_id)
    if payload.due_at and payload.due_at <= utcnow():
        raise ValidationError("Follow-up due date must be in the future.")
    assignee = _validate_admin_assignee(db, payload.assigned_admin_id)
    if payload.activity_type == "assignment" and assignee is None:
        raise ValidationError("Choose an active admin for assignment.")
    if payload.enquiry_id:
        enquiry = db.get(Enquiry, payload.enquiry_id)
        if not enquiry or enquiry.customer_id != customer.id:
            raise NotFound("Enquiry not found")
    if payload.order_id:
        order = db.get(Order, payload.order_id)
        if not order or order.customer_user_id != customer.id:
            raise NotFound("Order not found")
    if payload.activity_type == "follow_up" and payload.due_at is None:
        raise ValidationError("A follow-up requires a due date.")
    activity = CustomerActivity(
        customer_user_id=customer.id,
        actor_admin_id=admin.id,
        assigned_admin_id=assignee.id if assignee else None,
        enquiry_id=payload.enquiry_id,
        order_id=payload.order_id,
        activity_type=payload.activity_type,
        summary=payload.summary.strip(),
        details=payload.details.strip(),
        due_at=payload.due_at,
    )
    db.add(activity)
    db.flush()
    audit.record(
        db,
        admin,
        f"admin.customer_{payload.activity_type}_created",
        "user",
        customer.id,
        {"activity_id": activity.id, "enquiry_id": payload.enquiry_id, "order_id": payload.order_id},
    )
    db.commit()
    db.refresh(activity)
    return {
        "id": activity.id,
        "activity_type": activity.activity_type,
        "summary": activity.summary,
        "details": activity.details,
        "enquiry_id": activity.enquiry_id,
        "order_id": activity.order_id,
        "assigned_admin_id": activity.assigned_admin_id,
        "actor_admin_id": activity.actor_admin_id,
        "actor_admin_name": admin.name,
        "due_at": activity.due_at,
        "completed_at": activity.completed_at,
        "source": "manual",
        "created_at": activity.created_at,
    }


@router.post("/customers/{customer_id}/assign")
def assign_customer(
    customer_id: str,
    payload: AdminCustomerAssignIn,
    admin: CurrentAdmin,
    db: Session = Depends(get_db),
):
    customer = _admin_customer(db, customer_id)
    assignee = _validate_admin_assignee(db, payload.assigned_admin_id)
    previous_assignment = (
        db.query(CustomerActivity)
        .filter(
            CustomerActivity.customer_user_id == customer.id,
            CustomerActivity.activity_type == "assignment",
            CustomerActivity.enquiry_id.is_(None),
        )
        .order_by(CustomerActivity.created_at.desc(), CustomerActivity.id.desc())
        .first()
    )
    previous_assignee = (
        db.get(User, previous_assignment.assigned_admin_id)
        if previous_assignment and previous_assignment.assigned_admin_id
        else None
    )
    activity = CustomerActivity(
        customer_user_id=customer.id,
        actor_admin_id=admin.id,
        assigned_admin_id=assignee.id if assignee else None,
        activity_type="assignment",
        summary="Customer assignment changed",
        details=(
            f"{previous_assignee.name if previous_assignee else 'Unassigned'} → "
            f"{assignee.name if assignee else 'Unassigned'}"
        ),
    )
    db.add(activity)
    audit.record(
        db,
        admin,
        "admin.customer_assigned",
        "user",
        customer.id,
        {"assigned_admin_id": assignee.id if assignee else None},
    )
    db.commit()
    return {"assigned_admin_id": assignee.id if assignee else None}


@router.patch("/customer-activities/{activity_id}/complete")
def complete_customer_follow_up(
    activity_id: str,
    admin: CurrentAdmin,
    db: Session = Depends(get_db),
):
    activity = db.get(CustomerActivity, activity_id)
    if not activity or activity.activity_type != "follow_up":
        raise NotFound("Follow-up not found")
    if not activity.completed_at:
        activity.completed_at = utcnow()
        audit.record(
            db,
            admin,
            "admin.customer_follow_up_completed",
            "user",
            activity.customer_user_id,
            {"activity_id": activity.id},
        )
        db.commit()
    return {"id": activity.id, "completed_at": activity.completed_at}


@router.patch("/enquiries/{enquiry_id}/lead")
def update_admin_lead(
    enquiry_id: str,
    payload: AdminLeadUpdateIn,
    admin: CurrentAdmin,
    db: Session = Depends(get_db),
):
    enquiry = db.get(Enquiry, enquiry_id)
    if not enquiry:
        raise NotFound("Enquiry not found")
    if not payload.model_fields_set.intersection({"lead_status", "priority", "assigned_admin_id"}):
        raise ValidationError("Provide a lead status, priority, or assignment.")
    changed: list[tuple[str, str, str]] = []
    lead_assignee = None
    if payload.lead_status is not None and payload.lead_status != enquiry.admin_lead_status:
        changed.append(("lead_status", enquiry.admin_lead_status, payload.lead_status))
        enquiry.admin_lead_status = payload.lead_status
    if payload.priority is not None and payload.priority != enquiry.admin_priority:
        changed.append(("priority", enquiry.admin_priority, payload.priority))
        enquiry.admin_priority = payload.priority
    if "assigned_admin_id" in payload.model_fields_set:
        lead_assignee = _validate_admin_assignee(db, payload.assigned_admin_id)
        next_assignee_id = lead_assignee.id if lead_assignee else None
        if next_assignee_id != enquiry.admin_assigned_user_id:
            changed.append(
                ("assigned_admin_id", enquiry.admin_assigned_user_id or "", next_assignee_id or "")
            )
            enquiry.admin_assigned_user_id = next_assignee_id
    for field, previous, current in changed:
        if field == "assigned_admin_id":
            previous_user = db.get(User, previous) if previous else None
            detail = (
                f"{previous_user.name if previous_user else 'Unassigned'} → "
                f"{lead_assignee.name if lead_assignee else 'Unassigned'}"
            )
        else:
            detail = f"{previous or 'none'} → {current or 'none'}"
        db.add(
            CustomerActivity(
                customer_user_id=enquiry.customer_id,
                actor_admin_id=admin.id,
                assigned_admin_id=enquiry.admin_assigned_user_id,
                enquiry_id=enquiry.id,
                activity_type={
                    "lead_status": "lead_status_changed",
                    "priority": "lead_priority_changed",
                    "assigned_admin_id": "assignment",
                }[field],
                summary=f"Lead {field.replace('_', ' ')} changed",
                details=detail,
            )
        )
    audit.record(
        db,
        admin,
        "admin.enquiry_lead_updated",
        "enquiry",
        enquiry.id,
        {
            "lead_status": enquiry.admin_lead_status,
            "priority": enquiry.admin_priority,
            "assigned_admin_id": enquiry.admin_assigned_user_id,
            "changed_fields": [field for field, _previous, _current in changed],
        },
    )
    db.commit()
    return {
        "id": enquiry.id,
        "lead_status": enquiry.admin_lead_status,
        "priority": enquiry.admin_priority,
        "assigned_admin_id": enquiry.admin_assigned_user_id,
    }


@router.get("/sellers", response_model=Page[dict])
def sellers(
    _admin: CurrentAdmin,
    db: Session = Depends(get_db),
    q: str | None = Query(default=None, max_length=120),
    status: str | None = Query(default=None, max_length=20),
    verification_status: str | None = Query(default=None, max_length=20),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=1, le=100),
):
    query = db.query(Seller)
    if q:
        like = f"%{q.strip()}%"
        query = query.filter(
            or_(Seller.business_name.ilike(like), Seller.city.ilike(like), Seller.slug.ilike(like))
        )
    if status:
        query = query.filter(Seller.status == status)
    if verification_status:
        query = query.filter(Seller.verification_status == verification_status)
    query = query.order_by(Seller.created_at.desc())
    rows, total = paginate(query, page, page_size)
    pages = max(1, math.ceil(total / page_size))
    items = []
    for seller in rows:
        website = db.query(SellerWebsite).filter(SellerWebsite.seller_id == seller.id).first()
        items.append(
            {
                "id": seller.id,
                "slug": seller.slug,
                "business_name": seller.business_name,
                "owner_name": seller.owner_name,
                "seller_type": seller.seller_type,
                "city": seller.city,
                "verification_status": seller.verification_status,
                "status": seller.status,
                "total_enquiries": seller.total_enquiries,
                "response_rate": seller.response_rate,
                "plan": seller.plan,
                "is_sponsored": seller.is_sponsored,
                "created_at": seller.created_at,
                "website_slug": website.slug if website else "",
                "website_url": seller.website_url,
                "website_status": website.status if website else "",
                "website_mode": website.mode if website else "",
                "website_checkout_label": website.checkout_label if website else "",
                "product_count": db.query(Product).filter(Product.seller_id == seller.id).count(),
                "open_reports": db.query(Report)
                .filter(Report.target_type == "seller", Report.target_id == seller.id, Report.status == "open")
                .count(),
            }
        )
    return Page[dict](items=items, total=total, page=page, page_size=page_size, pages=pages)


@router.post("/sellers/{seller_id}/status", response_model=MessageOut)
def set_seller_status(
    seller_id: str, payload: SellerStatusIn, admin: CurrentAdmin, db: Session = Depends(get_db)
):
    seller = db.get(Seller, seller_id)
    if not seller:
        raise NotFound("Seller not found")
    seller.status = payload.status
    notify(
        db,
        seller.user_id,
        "seller.status_changed",
        "Your shop status changed",
        f"MinuteWay set your shop to {payload.status}. {payload.reason}".strip(),
        "/seller/profile",
    )
    audit.record(db, admin, "admin.seller_status", "seller", seller.id, {"status": payload.status, "reason": payload.reason})
    db.commit()
    return MessageOut(message=f"Seller set to {payload.status}")


@router.post("/sellers/{seller_id}/plan", response_model=MessageOut)
def set_seller_plan(
    seller_id: str, payload: SellerPlanIn, admin: CurrentAdmin, db: Session = Depends(get_db)
):
    seller = db.get(Seller, seller_id)
    if not seller:
        raise NotFound("Seller not found")
    seller.plan = payload.plan
    seller.is_sponsored = payload.is_sponsored
    seller.sponsored_until = payload.sponsored_until
    audit.record(
        db, admin, "admin.seller_plan_changed", "seller", seller.id,
        {"plan": payload.plan, "is_sponsored": payload.is_sponsored},
    )
    db.commit()
    return MessageOut(message="Seller plan and sponsorship updated")


@router.post("/products/{product_id}/sponsor", response_model=MessageOut)
def sponsor_product(
    product_id: str, payload: ProductSponsorIn, admin: CurrentAdmin, db: Session = Depends(get_db)
):
    product = db.get(Product, product_id)
    if not product:
        raise NotFound("Product not found")
    product.is_sponsored = payload.is_sponsored
    product.sponsored_until = payload.sponsored_until
    audit.record(
        db, admin, "admin.product_sponsorship_changed", "product", product.id,
        {"is_sponsored": payload.is_sponsored},
    )
    db.commit()
    return MessageOut(message="Product sponsorship updated")


@router.get("/verifications", response_model=Page[dict])
def verifications(
    _admin: CurrentAdmin,
    db: Session = Depends(get_db),
    status: str | None = Query(default=None, max_length=20),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=1, le=100),
):
    query = db.query(VerificationRequest, Seller).join(Seller, Seller.id == VerificationRequest.seller_id)
    if status:
        query = query.filter(VerificationRequest.status == status)
    query = query.order_by(VerificationRequest.submitted_at.desc())
    rows, total = paginate(query, page, page_size)
    pages = max(1, math.ceil(total / page_size))
    items = []
    for request, seller in rows:
        data = verification_output(request, "/admin/verifications").model_dump()
        data["business_name"] = seller.business_name
        data["seller_slug"] = seller.slug
        data["seller_verification_status"] = seller.verification_status
        items.append(data)
    return Page[dict](items=items, total=total, page=page, page_size=page_size, pages=pages)


@router.get("/verifications/{request_id}/documents/{document_type}")
def admin_verification_document(
    request_id: str,
    document_type: Literal["address", "identity"],
    admin: CurrentAdmin,
    db: Session = Depends(get_db),
) -> Response:
    row = db.get(VerificationRequest, request_id)
    if not row:
        raise NotFound("Verification request not found")
    path = row.address_proof_path if document_type == "address" else row.id_proof_path
    if not path:
        raise NotFound("Verification document not found")
    response = verification_document_response(path, row.seller_id)
    audit.record(
        db, admin, "admin.verification_document_accessed", "verification", row.id,
        {"document_type": document_type},
    )
    db.commit()
    return response


@router.post("/verifications/{request_id}/decision", response_model=VerificationOut)
def verification_decision(
    request_id: str,
    payload: VerificationDecisionIn,
    admin: CurrentAdmin,
    db: Session = Depends(get_db),
):
    request = db.get(VerificationRequest, request_id)
    if not request:
        raise NotFound("Verification request not found")
    if request.status != "pending":
        raise ValidationError("This request has already been reviewed")
    seller = db.get(Seller, request.seller_id)
    if not seller:
        raise NotFound("Seller not found")
    request.status = "approved" if payload.action == "approve" else "rejected"
    request.reviewer_id = admin.id
    request.reviewed_at = utcnow()
    if payload.action == "approve":
        seller.verification_status = "verified"
        request.rejection_reason = ""
        body = "Your business verification was approved."
    else:
        seller.verification_status = "rejected"
        request.rejection_reason = payload.reason.strip() or "Documents did not meet our requirements."
        body = f"Your verification was rejected: {request.rejection_reason}"
    record_seller_verification(db, seller, request.id, request.status, admin.id)
    notify(db, seller.user_id, "verification.reviewed", "Verification decision", body, "/seller/verification")
    audit.record(
        db, admin, "admin.verification_decision", "verification", request.id,
        {"action": payload.action, "reason": payload.reason},
    )
    db.commit()
    return verification_output(request, "/admin/verifications")


@router.get("/reports", response_model=Page[ReportOut])
def reports(
    _admin: CurrentAdmin,
    db: Session = Depends(get_db),
    status: str | None = Query(default=None, max_length=20),
    target_type: str | None = Query(default=None, max_length=20),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=1, le=100),
):
    query = db.query(Report)
    if status:
        query = query.filter(Report.status == status)
    if target_type:
        query = query.filter(Report.target_type == target_type)
    query = query.order_by(Report.created_at.desc())
    rows, total = paginate(query, page, page_size)
    pages = max(1, math.ceil(total / page_size))
    return Page[ReportOut](
        items=[ReportOut.model_validate(r) for r in rows],
        total=total, page=page, page_size=page_size, pages=pages,
    )


@router.post("/reports/{report_id}/resolve", response_model=ReportOut)
def resolve_report(
    report_id: str, payload: ReportResolveIn, admin: CurrentAdmin, db: Session = Depends(get_db)
):
    report = db.get(Report, report_id)
    if not report:
        raise NotFound("Report not found")
    report.status = "resolved" if payload.action == "resolve" else "dismissed"
    report.resolution_note = payload.note.strip()
    report.resolved_by = admin.id
    report.resolved_at = utcnow()
    if report.reporter_user_id and payload.action == "resolve":
        notify(
            db, report.reporter_user_id, "report.resolved", "Your report was reviewed",
            "Thank you. Our moderation team has taken action.", "/",
        )
    audit.record(db, admin, "admin.report_resolved", "report", report.id, {"action": payload.action})
    db.commit()
    return ReportOut.model_validate(report)


@router.get("/products", response_model=Page[dict])
def moderation_products(
    _admin: CurrentAdmin,
    db: Session = Depends(get_db),
    status: str | None = Query(default=None, max_length=20),
    q: str | None = Query(default=None, max_length=120),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=1, le=100),
):
    query = db.query(Product, Seller).join(Seller, Seller.id == Product.seller_id)
    if status:
        query = query.filter(Product.status == status)
    if q:
        query = query.filter(Product.name.ilike(f"%{q.strip()}%"))
    query = query.order_by(Product.updated_at.desc())
    rows, total = paginate(query, page, page_size)
    pages = max(1, math.ceil(total / page_size))
    items = []
    for product, seller in rows:
        items.append(
            {
                "id": product.id,
                "name": product.name,
                "status": product.status,
                "price_paise": product.price_paise,
                "seller_id": seller.id,
                "business_name": seller.business_name,
                "city": product.city,
                "is_sponsored": product.is_sponsored,
                "created_at": product.created_at,
                "open_reports": db.query(Report)
                .filter(Report.target_type == "product", Report.target_id == product.id, Report.status == "open")
                .count(),
            }
        )
    return Page[dict](items=items, total=total, page=page, page_size=page_size, pages=pages)


@router.post("/products/{product_id}/moderate", response_model=MessageOut)
def moderate_product(
    product_id: str, payload: ProductModerateIn, admin: CurrentAdmin, db: Session = Depends(get_db)
):
    product = db.get(Product, product_id)
    if not product:
        raise NotFound("Product not found")
    if payload.action == "approve":
        product.status = "active"
        body = f"Your listing '{product.name}' is now live."
    else:
        product.status = "archived"
        body = f"Your listing '{product.name}' was removed: {payload.reason or 'policy review'}."
    seller = db.get(Seller, product.seller_id)
    if seller:
        notify(db, seller.user_id, "product.moderated", "Listing moderation", body, "/seller/products")
    audit.record(
        db, admin, "admin.product_moderated", "product", product.id,
        {"action": payload.action, "reason": payload.reason},
    )
    db.commit()
    return MessageOut(message=f"Product {product.status}")


@router.get("/apps", response_model=Page[AppOut])
def apps(
    _admin: CurrentAdmin,
    db: Session = Depends(get_db),
    status: str | None = Query(default=None, max_length=20),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=1, le=100),
):
    query = db.query(App)
    if status:
        query = query.filter(App.status == status)
    query = query.order_by(App.updated_at.desc())
    rows, total = paginate(query, page, page_size)
    pages = max(1, math.ceil(total / page_size))
    return Page[AppOut](
        items=[AppOut.model_validate(a) for a in rows],
        total=total, page=page, page_size=page_size, pages=pages,
    )


@router.post("/apps/{app_id}/review", response_model=AppOut)
def review_app(
    app_id: str, payload: AppReviewIn, admin: CurrentAdmin, db: Session = Depends(get_db)
):
    app = db.get(App, app_id)
    if not app:
        raise NotFound("App not found")
    if payload.action == "approve":
        app.status = "approved"
        app.rejection_reason = ""
        body = f"Your app '{app.name}' was approved and is now in the marketplace."
    elif payload.action == "reject":
        app.status = "rejected"
        app.rejection_reason = payload.reason.strip() or "Did not meet marketplace requirements."
        body = f"Your app '{app.name}' was rejected: {app.rejection_reason}"
    else:
        app.status = "suspended"
        app.rejection_reason = payload.reason.strip()
        body = f"Your app '{app.name}' was suspended: {app.rejection_reason}"
    app.reviewed_by = admin.id
    app.reviewed_at = utcnow()
    notify(db, app.developer_user_id, "app.reviewed", "App review decision", body, "/developer/apps")
    audit.record(
        db, admin, "admin.app_reviewed", "app", app.id,
        {"action": payload.action, "reason": payload.reason},
    )
    db.commit()
    return AppOut.model_validate(app)


@router.get("/trust", response_model=Page[TrustRecordOut])
def trust_records(
    _admin: CurrentAdmin,
    db: Session = Depends(get_db),
    subject_type: str | None = Query(default=None, max_length=30),
    status: str | None = Query(default=None, max_length=20),
    seller_id: str | None = Query(default=None, max_length=36),
    q: str | None = Query(default=None, max_length=120),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=1, le=100),
):
    query = db.query(TrustRecord)
    if subject_type:
        query = query.filter(TrustRecord.subject_type == subject_type)
    if status:
        query = query.filter(TrustRecord.status == status)
    if seller_id:
        query = query.filter(TrustRecord.seller_id == seller_id)
    if q:
        like = f"%{q.strip()}%"
        query = query.filter(
            or_(
                TrustRecord.title.ilike(like),
                TrustRecord.summary.ilike(like),
                TrustRecord.public_id.ilike(like),
                TrustRecord.subject_id.ilike(like),
            )
        )
    query = query.order_by(TrustRecord.created_at.desc())
    rows, total = paginate(query, page, page_size)
    pages = max(1, math.ceil(total / page_size))
    return Page[TrustRecordOut](
        items=[TrustRecordOut.model_validate(row) for row in rows],
        total=total, page=page, page_size=page_size, pages=pages,
    )


@router.get("/trust/summary")
def trust_summary(_admin: CurrentAdmin, db: Session = Depends(get_db)):
    by_status = dict(
        db.query(TrustRecord.status, func.count(TrustRecord.id))
        .group_by(TrustRecord.status)
        .all()
    )
    by_type = dict(
        db.query(TrustRecord.subject_type, func.count(TrustRecord.id))
        .group_by(TrustRecord.subject_type)
        .all()
    )
    return {
        "records": sum(by_status.values()),
        "by_status": by_status,
        "by_subject_type": by_type,
        "warranties": db.query(WarrantyRegistration).count(),
        "verified_sellers": db.query(Seller).filter(Seller.verification_status == "verified").count(),
    }


@router.get("/apps/{app_id}/installations")
def app_installations(app_id: str, _admin: CurrentAdmin, db: Session = Depends(get_db)):
    app = db.get(App, app_id)
    if not app:
        raise NotFound("App not found")
    rows = (
        db.query(AppInstallation)
        .filter(AppInstallation.app_id == app_id)
        .order_by(AppInstallation.installed_at.desc())
        .all()
    )
    return {
        "app_id": app.id,
        "app_name": app.name,
        "installations": [
            {
                "id": row.id,
                "seller_id": row.seller_id,
                "status": row.status,
                "enabled": row.enabled,
                "version": row.installed_version,
                "last_error": row.last_error,
                "installed_at": row.installed_at,
            }
            for row in rows
        ],
    }


@router.get("/enquiries", response_model=Page[dict])
def enquiries(
    _admin: CurrentAdmin,
    db: Session = Depends(get_db),
    status: str | None = Query(default=None, max_length=30),
    enquiry_type: str | None = Query(default=None, max_length=30),
    q: str | None = Query(default=None, max_length=120),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=1, le=100),
):
    query = db.query(Enquiry, Seller, User).join(Seller, Seller.id == Enquiry.seller_id).join(User, User.id == Enquiry.customer_id)
    if status:
        query = query.filter(Enquiry.status == status)
    if enquiry_type:
        query = query.filter(Enquiry.enquiry_type == enquiry_type)
    if q:
        like = f"%{q.strip()}%"
        query = query.filter(or_(Enquiry.number.ilike(like), Enquiry.contact_name.ilike(like), Seller.business_name.ilike(like)))
    query = query.order_by(Enquiry.created_at.desc())
    rows, total = paginate(query, page, page_size)
    pages = max(1, math.ceil(total / page_size))
    items = []
    for enquiry, seller, customer in rows:
        items.append({
            "id": enquiry.id,
            "number": enquiry.number,
            "status": enquiry.status,
            "enquiry_type": enquiry.enquiry_type,
            "buyer_type": enquiry.buyer_type,
            "contact_name": enquiry.contact_name,
            "contact_email": enquiry.contact_email,
            "company_name": enquiry.company_name,
            "seller_id": seller.id,
            "business_name": seller.business_name,
            "customer_id": customer.id,
            "customer_email": customer.email,
            "estimated_total_paise": enquiry.estimated_total_paise,
            "created_at": enquiry.created_at,
        })
    return Page[dict](items=items, total=total, page=page, page_size=page_size, pages=pages)


@router.get("/integrations", response_model=Page[dict])
def integrations(
    _admin: CurrentAdmin,
    db: Session = Depends(get_db),
    provider: str | None = Query(default=None, max_length=30),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=1, le=100),
):
    query = db.query(IntegrationConnection, Seller).join(Seller, Seller.id == IntegrationConnection.seller_id)
    if provider:
        query = query.filter(IntegrationConnection.provider == provider)
    query = query.order_by(IntegrationConnection.created_at.desc())
    rows, total = paginate(query, page, page_size)
    pages = max(1, math.ceil(total / page_size))
    items = []
    for connection, seller in rows:
        items.append({
            "id": connection.id,
            "provider": connection.provider,
            "name": connection.name,
            "base_url": connection.base_url,
            "status": connection.status,
            "sync_status": connection.sync_status,
            "last_synced_at": connection.last_synced_at,
            "last_error": connection.last_error,
            "seller_id": seller.id,
            "business_name": seller.business_name,
            "mapped_products": db.query(IntegrationProductMap).filter(IntegrationProductMap.integration_id == connection.id).count(),
            "leads": db.query(IntegrationLead).filter(IntegrationLead.integration_id == connection.id).count(),
            "created_at": connection.created_at,
        })
    return Page[dict](items=items, total=total, page=page, page_size=page_size, pages=pages)


@router.get("/audit-logs", response_model=Page[dict])
def audit_logs(
    _admin: CurrentAdmin,
    db: Session = Depends(get_db),
    action: str | None = Query(default=None, max_length=80),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=50, ge=1, le=200),
):
    query = db.query(AuditLog)
    if action:
        query = query.filter(AuditLog.action.ilike(f"%{action}%"))
    query = query.order_by(AuditLog.created_at.desc())
    rows, total = paginate(query, page, page_size)
    pages = max(1, math.ceil(total / page_size))
    items = []
    for row in rows:
        actor = db.get(User, row.actor_user_id) if row.actor_user_id else None
        items.append(
            {
                "id": row.id,
                "action": row.action,
                "target_type": row.target_type,
                "target_id": row.target_id,
                "meta": row.meta,
                "ip": row.ip,
                "created_at": row.created_at,
                "actor_email": actor.email if actor else "system",
            }
        )
    return Page[dict](items=items, total=total, page=page, page_size=page_size, pages=pages)
