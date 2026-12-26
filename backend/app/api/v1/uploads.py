from fastapi import APIRouter, Depends, File, Query, UploadFile
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.core.deps import CurrentUser
from app.core.errors import Forbidden, ValidationError
from app.models import Seller
from app.services import audit
from app.services.storage import save_image
from app.services.verification_documents import save_verification_proof

router = APIRouter(tags=["uploads"])

ALLOWED_FOLDERS = {"products", "logos", "banners", "proofs", "apps"}


@router.post("/uploads", status_code=201)
def upload(
    user: CurrentUser,
    db: Session = Depends(get_db),
    file: UploadFile = File(...),
    folder: str = Query(default="products"),
):
    if folder not in ALLOWED_FOLDERS:
        raise ValidationError(f"folder must be one of {sorted(ALLOWED_FOLDERS)}")
    if folder == "proofs":
        seller = db.query(Seller).filter(Seller.user_id == user.id).first()
        if not seller:
            raise Forbidden("A seller profile is required to upload verification documents")
        path = save_verification_proof(file, seller.id)
        audit.record(db, user, "verification.document_uploaded", "seller", seller.id)
        db.commit()
    else:
        path = save_image(file, folder)
    return {"path": path}
