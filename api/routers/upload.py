"""Upload router for file uploads."""

from uuid import UUID

from fastapi import APIRouter, Depends, UploadFile, File, status
from fastapi.responses import JSONResponse

from app.services.auth import get_current_user_id
from app.services.storage_service import storage_service
from app.services.models import UploadResponse

router = APIRouter(prefix="/upload", tags=["upload"])


@router.post("/image", response_model=UploadResponse)
async def upload_image(
    file: UploadFile = File(...),
    user_id: UUID = Depends(get_current_user_id),
):
    """
    Upload an image to storage.

    Args:
        file: Image file (JPEG or PNG, max 10MB)
        user_id: Current user ID (from token)

    Returns:
        Upload response with URL and metadata
    """
    result = await storage_service.upload_image(file, str(user_id))
    return UploadResponse(**result)


@router.delete("/image/{key:path}")
async def delete_image(
    key: str,
    user_id: UUID = Depends(get_current_user_id),
):
    """
    Delete an image from storage.

    Args:
        key: Storage key of the file
        user_id: Current user ID (from token)

    Returns:
        Success response
    """
    # TODO: Verify user owns the file before deletion
    await storage_service.delete_image(key)
    return JSONResponse(
        status_code=status.HTTP_200_OK,
        content={"message": "File deleted successfully"},
    )
