from typing import Literal
from uuid import uuid4

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status

from backend.config import get_settings
from backend.dependencies.auth import require_admin
from backend.models import User
from backend.utils.uploads import detect_image_type

router = APIRouter(prefix="/api/uploads", tags=["Uploads"])
settings = get_settings()


@router.post("/image", status_code=status.HTTP_201_CREATED)
async def upload_image(
    kind: Literal["logos", "categories", "misc"] = "logos",
    file: UploadFile = File(...),
    admin: User = Depends(require_admin),
):
    """Admin only. Returns {"url": "/uploads/logos/<random>.png"} to store in a shop's logo_url."""
    max_bytes = settings.MAX_UPLOAD_MB * 1024 * 1024
    data = await file.read(max_bytes + 1)
    if len(data) > max_bytes:
        raise HTTPException(413, f"Image is too large (max {settings.MAX_UPLOAD_MB} MB)")
    extension = detect_image_type(data[:16])
    if extension is None:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Only JPG, PNG or WEBP images are allowed")
    folder = settings.upload_path / kind
    folder.mkdir(parents=True, exist_ok=True)
    name = f"{uuid4().hex}.{extension}"  # our own random name; the uploaded file name is never used
    (folder / name).write_bytes(data)
    return {"url": f"/uploads/{kind}/{name}"}
