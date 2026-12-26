import secrets
from pathlib import Path, PurePosixPath
from urllib.parse import urlsplit

from fastapi import UploadFile
from fastapi.responses import Response

from app.core.config import settings
from app.core.errors import NotFound, ValidationError
from app.models import VerificationRequest
from app.schemas.models import VerificationOut
from app.services.storage import ALLOWED, read_image_upload


def save_verification_proof(upload: UploadFile, seller_id: str) -> str:
    if not seller_id or seller_id in {".", ".."} or "/" in seller_id or "\\" in seller_id:
        raise ValidationError("Invalid seller")
    data, content_type = read_image_upload(upload)
    name = f"{seller_id}/{secrets.token_hex(16)}{ALLOWED[content_type]}"
    target = Path(settings.upload_dir) / "proofs" / name
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(data)
    return f"/uploads/proofs/{name}"


def validate_seller_proof(path: str, seller_id: str) -> None:
    try:
        _local_proof_path(path, seller_id, allow_legacy=False)
    except NotFound as exc:
        raise ValidationError("Upload a valid verification document for this seller") from exc


def verification_output(row: VerificationRequest, route_prefix: str) -> VerificationOut:
    output = VerificationOut.model_validate(row)
    if output.address_proof_path:
        output.address_proof_path = f"{route_prefix}/{row.id}/documents/address"
    if output.id_proof_path:
        output.id_proof_path = f"{route_prefix}/{row.id}/documents/identity"
    return output


def verification_document_response(path: str, seller_id: str) -> Response:
    if path.startswith("/uploads/"):
        content, content_type, suffix = _read_local_proof(path, seller_id)
    else:
        content, content_type, suffix = _read_s3_proof(path)
    return Response(
        content=content,
        media_type=content_type,
        headers={
            "Cache-Control": "private, no-store",
            "Content-Disposition": f'attachment; filename="verification-proof{suffix}"',
            "X-Content-Type-Options": "nosniff",
        },
    )


def _validate_proof_key(key: str, seller_id: str, allow_legacy: bool) -> tuple[str, ...]:
    parts = PurePosixPath(key).parts
    if (
        "\\" in key
        or not parts
        or parts[0] != "proofs"
        or any(part in ("", ".", "..") for part in parts)
    ):
        raise NotFound("Verification document not found")
    if len(parts) == 2 and not allow_legacy:
        raise NotFound("Verification document not found")
    if len(parts) == 3 and seller_id and parts[1] != seller_id:
        raise NotFound("Verification document not found")
    if len(parts) not in (2, 3):
        raise NotFound("Verification document not found")
    if parts[-1].rsplit(".", 1)[-1].lower() not in {"jpg", "png", "webp"}:
        raise NotFound("Verification document not found")
    return parts


def _local_proof_path(path: str, seller_id: str, allow_legacy: bool) -> Path:
    parsed = urlsplit(path)
    if (
        parsed.scheme
        or parsed.netloc
        or parsed.query
        or parsed.fragment
        or not parsed.path.startswith("/uploads/")
    ):
        raise NotFound("Verification document not found")
    key = parsed.path.removeprefix("/uploads/")
    parts = _validate_proof_key(key, seller_id, allow_legacy)
    root = Path(settings.upload_dir).resolve()
    try:
        target = (root.joinpath(*parts)).resolve(strict=True)
    except FileNotFoundError as exc:
        raise NotFound("Verification document not found") from exc
    if not target.is_relative_to(root) or not target.is_file():
        raise NotFound("Verification document not found")
    return target


def _read_local_proof(path: str, seller_id: str) -> tuple[bytes, str, str]:
    target = _local_proof_path(path, seller_id, allow_legacy=True)
    suffix = target.suffix.lower()
    content_type = {".jpg": "image/jpeg", ".png": "image/png", ".webp": "image/webp"}[suffix]
    if target.stat().st_size > settings.max_upload_bytes:
        raise ValidationError("Verification document exceeds the allowed size")
    content = target.read_bytes()
    if len(content) > settings.max_upload_bytes:
        raise ValidationError("Verification document exceeds the allowed size")
    return content, content_type, suffix


def _s3_proof_key(path: str) -> str:
    parsed = urlsplit(path)
    endpoint = urlsplit(settings.s3_endpoint) if settings.s3_endpoint else None
    if (
        (not endpoint and parsed.scheme != "https")
        or parsed.username
        or parsed.password
        or parsed.query
        or parsed.fragment
        or "%" in parsed.path
    ):
        raise NotFound("Verification document not found")
    if endpoint:
        prefix = f"{endpoint.path.rstrip('/')}/{settings.s3_bucket}/"
        if (
            parsed.scheme != endpoint.scheme
            or parsed.netloc != endpoint.netloc
            or not parsed.path.startswith(prefix)
        ):
            raise NotFound("Verification document not found")
        key = parsed.path.removeprefix(prefix)
    else:
        expected_host = f"{settings.s3_bucket}.s3.{settings.s3_region}.amazonaws.com"
        if parsed.netloc != expected_host:
            raise NotFound("Verification document not found")
        key = parsed.path.removeprefix("/")
    _validate_proof_key(key, "", allow_legacy=True)
    return key


def _read_s3_proof(path: str) -> tuple[bytes, str, str]:
    if not (settings.s3_bucket and settings.s3_access_key and settings.s3_secret_key):
        raise NotFound("Verification document not found")
    key = _s3_proof_key(path)
    import boto3
    from botocore.exceptions import ClientError

    client = boto3.client(
        "s3",
        endpoint_url=settings.s3_endpoint or None,
        region_name=settings.s3_region,
        aws_access_key_id=settings.s3_access_key,
        aws_secret_access_key=settings.s3_secret_key,
    )
    try:
        result = client.get_object(Bucket=settings.s3_bucket, Key=key)
    except ClientError as exc:
        if exc.response.get("Error", {}).get("Code") in {"404", "NoSuchKey", "NotFound"}:
            raise NotFound("Verification document not found") from exc
        raise
    body = result["Body"]
    try:
        content = body.read(settings.max_upload_bytes + 1)
    finally:
        body.close()
    if len(content) > settings.max_upload_bytes:
        raise ValidationError("Verification document exceeds the allowed size")
    suffix = PurePosixPath(key).suffix.lower()
    content_type = result.get("ContentType", "")
    if content_type not in ALLOWED:
        content_type = {".jpg": "image/jpeg", ".png": "image/png", ".webp": "image/webp"}[suffix]
    return content, content_type, suffix
