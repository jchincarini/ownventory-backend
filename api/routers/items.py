"""Items router for inventory item endpoints."""

from uuid import UUID

from fastapi import APIRouter, Depends, Query, UploadFile, File
from fastapi.responses import JSONResponse

from app.services.auth import get_current_user_id
from app.services.item_service import item_service
from app.services.models import (
    InventoryItem,
    InventoryItemCreate,
    InventoryItemUpdate,
    ItemsListResponse,
    ExpiringItemsResponse,
    ItemsListParams,
    ExpiringParams,
    Category,
    WarrantyStatus,
)

router = APIRouter(prefix="/items", tags=["items"])


@router.get("", response_model=ItemsListResponse)
async def list_items(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    category: Category | None = Query(None),
    warranty_status: WarrantyStatus | None = Query(None),
    sort_by: str = Query("created_at"),
    sort_order: str = Query("desc"),
    search: str | None = Query(None),
    user_id: UUID = Depends(get_current_user_id),
):
    """
    List user's items with pagination and filters.

    Args:
        page: Page number
        page_size: Items per page
        category: Filter by category
        warranty_status: Filter by warranty status
        sort_by: Sort field
        sort_order: Sort order (asc/desc)
        search: Search query
        user_id: Current user ID (from token)

    Returns:
        Items list response
    """
    params = ItemsListParams(
        page=page,
        page_size=page_size,
        category=category,
        warranty_status=warranty_status,
        sort_by=sort_by,
        sort_order=sort_order,
        search=search,
    )
    return await item_service.list_items(user_id, params)


@router.post("", response_model=InventoryItem)
async def create_item(
    item: InventoryItemCreate,
    user_id: UUID = Depends(get_current_user_id),
):
    """
    Create new inventory item.

    Args:
        item: Item creation data
        user_id: Current user ID (from token)

    Returns:
        Created inventory item
    """
    return await item_service.create_item(user_id, item)


@router.get("/{id}", response_model=InventoryItem)
async def get_item(
    id: UUID,
    user_id: UUID = Depends(get_current_user_id),
):
    """
    Get item by ID.

    Args:
        id: Item ID
        user_id: Current user ID (from token)

    Returns:
        Inventory item
    """
    return await item_service.get_item(user_id, id)


@router.patch("/{id}", response_model=InventoryItem)
async def update_item(
    id: UUID,
    update: InventoryItemUpdate,
    user_id: UUID = Depends(get_current_user_id),
):
    """
    Update inventory item.

    Args:
        id: Item ID
        update: Item update data
        user_id: Current user ID (from token)

    Returns:
        Updated inventory item
    """
    return await item_service.update_item(user_id, id, update)


@router.delete("/{id}")
async def delete_item(
    id: UUID,
    user_id: UUID = Depends(get_current_user_id),
):
    """
    Delete inventory item.

    Args:
        id: Item ID
        user_id: Current user ID (from token)

    Returns:
        Success response
    """
    await item_service.delete_item(user_id, id)
    return JSONResponse(content={"message": "Item deleted successfully"})


@router.post("/{id}/photos/item")
async def upload_item_photo(
    id: UUID,
    file: UploadFile = File(...),
    user_id: UUID = Depends(get_current_user_id),
):
    """
    Upload item photo.

    Args:
        id: Item ID
        file: Image file
        user_id: Current user ID (from token)

    Returns:
        Upload response
    """
    return await item_service.upload_item_photo(user_id, id, file)


@router.post("/{id}/photos/receipt")
async def upload_receipt_photo(
    id: UUID,
    file: UploadFile = File(...),
    user_id: UUID = Depends(get_current_user_id),
):
    """
    Upload receipt photo.

    Args:
        id: Item ID
        file: Image file
        user_id: Current user ID (from token)

    Returns:
        Upload response
    """
    return await item_service.upload_receipt_photo(user_id, id, file)


@router.get("/expiring", response_model=ExpiringItemsResponse)
async def get_expiring_warranties(
    days: int = Query(30, ge=1, le=365),
    user_id: UUID = Depends(get_current_user_id),
):
    """
    Get warranties expiring soon.

    Args:
        days: Number of days to look ahead (default 30)
        user_id: Current user ID (from token)

    Returns:
        Expiring warranties response
    """
    return await item_service.get_expiring_warranties(user_id, days)


@router.get("/search")
async def search_items(
    q: str = Query(..., min_length=1),
    limit: int = Query(20, ge=1, le=100),
    user_id: UUID = Depends(get_current_user_id),
):
    """
    Search items by name.

    Args:
        q: Search query
        limit: Maximum results
        user_id: Current user ID (from token)

    Returns:
        List of matching items
    """
    items = await item_service.search_items(user_id, q, limit)
    return {"items": items, "total": len(items)}
