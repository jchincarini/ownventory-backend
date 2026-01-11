"""Receipt parsing router."""

from fastapi import APIRouter, Depends, UploadFile, File, HTTPException, status

from app.services.auth import get_current_user_id
from app.services.receipt_service import receipt_service
from app.services.models import ParsedReceipt
from uuid import UUID

router = APIRouter(prefix="/receipts", tags=["receipts"])


@router.post("/parse", response_model=ParsedReceipt)
async def parse_receipt(
    file: UploadFile = File(...),
    user_id: UUID = Depends(get_current_user_id),
):
    """
    Parse receipt image and extract data.

    Args:
        file: Receipt image file (JPEG or PNG)
        user_id: Current user ID (from token)

    Returns:
        Parsed receipt data
    """
    # Validate file type
    content_type = file.content_type or "application/octet-stream"
    if content_type not in {"image/jpeg", "image/jpg", "image/png"}:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid file type. Allowed types: image/jpeg, image/png",
        )

    # Read file content
    image_bytes = await file.read()

    try:
        # Parse receipt
        parsed_receipt = await receipt_service.parse_receipt(image_bytes, content_type)
        return parsed_receipt
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to parse receipt: {str(e)}",
        )
