"""Export router for export and sharing endpoints."""

from uuid import UUID

from fastapi import APIRouter, Depends
from fastapi.responses import Response, StreamingResponse

from app.services.auth import get_current_user_id
from app.services.export_service import export_service
from app.services.models import (
    ShareRequest,
    ShareResponse,
    SharedInventoryResponse,
)

router = APIRouter(prefix="/export", tags=["export"])


@router.get("/csv")
async def export_csv(user_id: UUID = Depends(get_current_user_id)):
    """
    Export inventory as CSV.

    Args:
        user_id: Current user ID (from token)

    Returns:
        CSV file download
    """
    csv_bytes = await export_service.export_csv(user_id)
    return Response(
        content=csv_bytes,
        media_type="text/csv",
        headers={"Content-Disposition": 'attachment; filename="inventory.csv"'},
    )


@router.get("/json")
async def export_json(user_id: UUID = Depends(get_current_user_id)):
    """
    Export inventory as JSON.

    Args:
        user_id: Current user ID (from token)

    Returns:
        JSON file download
    """
    json_bytes = await export_service.export_json(user_id)
    return Response(
        content=json_bytes,
        media_type="application/json",
        headers={"Content-Disposition": 'attachment; filename="inventory.json"'},
    )


@router.get("/pdf")
async def export_pdf(user_id: UUID = Depends(get_current_user_id)):
    """
    Export inventory as PDF (Pro only).

    Args:
        user_id: Current user ID (from token)

    Returns:
        PDF file download
    """
    pdf_bytes = await export_service.export_pdf(user_id)
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": 'attachment; filename="inventory.pdf"'},
    )


@router.post("/share", response_model=ShareResponse)
async def create_share_link(
    request: ShareRequest,
    user_id: UUID = Depends(get_current_user_id),
):
    """
    Create shareable link for inventory (Pro only).

    Args:
        request: Share request
        user_id: Current user ID (from token)

    Returns:
        Share response with token and URL
    """
    return await export_service.create_share_link(
        user_id,
        request.expires_in_days,
        request.include_values,
        request.include_photos,
    )


@router.get("/share/{token}", response_model=SharedInventoryResponse)
async def get_shared_inventory(token: str):
    """
    Get shared inventory by token (public endpoint).

    Args:
        token: Share token

    Returns:
        Shared inventory response
    """
    return await export_service.get_shared_inventory(token)
