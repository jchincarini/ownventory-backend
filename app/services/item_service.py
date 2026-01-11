"""Item service for inventory item CRUD operations."""

from datetime import datetime, date, timedelta
from typing import Optional
from uuid import UUID
from decimal import Decimal

from supabase import create_client, Client

from app.config import settings
from app.services.models import (
    InventoryItem,
    InventoryItemCreate,
    InventoryItemUpdate,
    Category,
    WarrantyStatus,
    ItemsListParams,
    ItemsListResponse,
    ExpiringItemsResponse,
)
from app.services.entitlement_service import entitlement_service
from app.services.storage_service import storage_service
from app.exceptions import NotFoundError, LimitReachedError


class ItemService:
    """Service for inventory item management."""

    def __init__(self):
        """Initialize item service."""
        self._client: Client | None = None

    @property
    def client(self) -> Client:
        """Get Supabase client (lazy initialization)."""
        if self._client is None:
            self._client = create_client(
                settings.supabase_url,
                settings.supabase_service_role_key,
            )
        return self._client

    async def list_items(
        self,
        user_id: UUID,
        params: ItemsListParams,
    ) -> ItemsListResponse:
        """
        List items with pagination and filters.

        Args:
            user_id: User ID
            params: Query parameters

        Returns:
            Items list response
        """
        query = (
            self.client.table("inventory_items")
            .select("*", count="exact")
            .eq("user_id", str(user_id))
        )

        # Apply filters
        if params.category:
            query = query.eq("category", params.category.value)
        if params.warranty_status:
            # Filter by warranty status
            today = date.today()
            thirty_days = today + timedelta(days=30)
            if params.warranty_status == WarrantyStatus.active:
                query = query.eq("has_warranty", True).gt("warranty_expiration", today.isoformat())
            elif params.warranty_status == WarrantyStatus.expiring:
                query = query.eq("has_warranty", True).gte("warranty_expiration", today.isoformat()).lte("warranty_expiration", thirty_days.isoformat())
            elif params.warranty_status == WarrantyStatus.expired:
                query = query.eq("has_warranty", True).lt("warranty_expiration", today.isoformat())
            elif params.warranty_status == WarrantyStatus.none:
                query = query.eq("has_warranty", False)
        if params.search:
            query = query.ilike("name", f"%{params.search}%")

        # Get total count
        count_result = query.execute()
        total = count_result.count if count_result.count else 0

        # Apply sorting
        sort_order = "desc" if params.sort_order == "desc" else "asc"
        query = query.order(params.sort_by, desc=(sort_order == "desc"))

        # Apply pagination
        offset = (params.page - 1) * params.page_size
        query = query.range(offset, offset + params.page_size - 1)

        result = query.execute()
        items_data = result.data if result.data else []

        items = []
        for item_data in items_data:
            items.append(self._parse_item(item_data))

        has_more = offset + len(items) < total

        return ItemsListResponse(
            items=items,
            total=total,
            page=params.page,
            page_size=params.page_size,
            has_more=has_more,
        )

    async def get_item(self, user_id: UUID, item_id: UUID) -> InventoryItem:
        """
        Get item by ID.

        Args:
            user_id: User ID
            item_id: Item ID

        Returns:
            Inventory item
        """
        result = (
            self.client.table("inventory_items")
            .select("*")
            .eq("id", str(item_id))
            .eq("user_id", str(user_id))
            .single()
            .execute()
        )

        if not result.data:
            raise NotFoundError("Inventory item", str(item_id))

        return self._parse_item(result.data)

    async def create_item(self, user_id: UUID, item_data: InventoryItemCreate) -> InventoryItem:
        """
        Create new inventory item.

        Args:
            user_id: User ID
            item_data: Item creation data

        Returns:
            Created inventory item
        """
        # Check item limit entitlement
        await entitlement_service.check_limit(user_id, "item_limit", increment=1)

        # Create item
        insert_data = {
            "user_id": str(user_id),
            "name": item_data.name,
            "category": item_data.category.value,
            "purchase_date": item_data.purchase_date.isoformat(),
            "purchase_value": float(item_data.purchase_value),
            "currency": item_data.currency,
            "has_warranty": item_data.has_warranty,
            "warranty_expiration": (
                item_data.warranty_expiration.isoformat() if item_data.warranty_expiration else None
            ),
            "serial_number": item_data.serial_number,
            "item_photo_url": item_data.item_photo_url,
            "receipt_photo_url": item_data.receipt_photo_url,
        }

        result = (
            self.client.table("inventory_items")
            .insert(insert_data)
            .execute()
        )

        if not result.data:
            raise Exception("Failed to create item")

        # Increment usage
        await entitlement_service.increment_usage(user_id, "item_limit", amount=1)

        return self._parse_item(result.data[0])

    async def update_item(
        self,
        user_id: UUID,
        item_id: UUID,
        update_data: InventoryItemUpdate,
    ) -> InventoryItem:
        """
        Update inventory item.

        Args:
            user_id: User ID
            item_id: Item ID
            update_data: Item update data

        Returns:
            Updated inventory item
        """
        # Check item exists and belongs to user
        await self.get_item(user_id, item_id)

        update_dict = {}
        if update_data.name is not None:
            update_dict["name"] = update_data.name
        if update_data.category is not None:
            update_dict["category"] = update_data.category.value
        if update_data.purchase_date is not None:
            update_dict["purchase_date"] = update_data.purchase_date.isoformat()
        if update_data.purchase_value is not None:
            update_dict["purchase_value"] = float(update_data.purchase_value)
        if update_data.currency is not None:
            update_dict["currency"] = update_data.currency
        if update_data.has_warranty is not None:
            update_dict["has_warranty"] = update_data.has_warranty
        if update_data.warranty_expiration is not None:
            update_dict["warranty_expiration"] = update_data.warranty_expiration.isoformat()
        if update_data.serial_number is not None:
            update_dict["serial_number"] = update_data.serial_number

        if update_dict:
            self.client.table("inventory_items").update(update_dict).eq("id", str(item_id)).execute()

        return await self.get_item(user_id, item_id)

    async def delete_item(self, user_id: UUID, item_id: UUID) -> None:
        """
        Delete inventory item.

        Args:
            user_id: User ID
            item_id: Item ID
        """
        # Get item first to check ownership and get photo URLs
        item = await self.get_item(user_id, item_id)

        # Delete photos from storage (optional - you might want to keep them)
        # if item.item_photo_url:
        #     await storage_service.delete_image(...)
        # if item.receipt_photo_url:
        #     await storage_service.delete_image(...)

        # Delete item
        self.client.table("inventory_items").delete().eq("id", str(item_id)).execute()

    async def upload_item_photo(
        self,
        user_id: UUID,
        item_id: UUID,
        file,
    ) -> dict:
        """
        Upload item photo.

        Args:
            user_id: User ID
            item_id: Item ID
            file: Upload file

        Returns:
            Upload response
        """
        # Check item exists and belongs to user
        await self.get_item(user_id, item_id)

        # Upload to storage
        upload_result = await storage_service.upload_image(file, str(user_id), folder="items")

        # Update item with photo URL
        self.client.table("inventory_items").update(
            {"item_photo_url": upload_result["url"]}
        ).eq("id", str(item_id)).execute()

        return upload_result

    async def upload_receipt_photo(
        self,
        user_id: UUID,
        item_id: UUID,
        file,
    ) -> dict:
        """
        Upload receipt photo.

        Args:
            user_id: User ID
            item_id: Item ID
            file: Upload file

        Returns:
            Upload response
        """
        # Check item exists and belongs to user
        await self.get_item(user_id, item_id)

        # Upload to storage
        upload_result = await storage_service.upload_image(file, str(user_id), folder="receipts")

        # Update item with receipt photo URL
        self.client.table("inventory_items").update(
            {"receipt_photo_url": upload_result["url"]}
        ).eq("id", str(item_id)).execute()

        return upload_result

    async def get_expiring_warranties(
        self,
        user_id: UUID,
        days: int = 30,
    ) -> ExpiringItemsResponse:
        """
        Get warranties expiring soon.

        Args:
            user_id: User ID
            days: Number of days to look ahead (default 30)

        Returns:
            Expiring warranties response
        """
        today = date.today()
        expiry_date = today + timedelta(days=days)

        result = (
            self.client.table("inventory_items")
            .select("*", count="exact")
            .eq("user_id", str(user_id))
            .eq("has_warranty", True)
            .gte("warranty_expiration", today.isoformat())
            .lte("warranty_expiration", expiry_date.isoformat())
            .order("warranty_expiration", desc=False)
            .execute()
        )

        items_data = result.data if result.data else []
        items = [self._parse_item(item_data) for item_data in items_data]
        total = result.count if result.count else 0

        return ExpiringItemsResponse(items=items, total=total)

    async def search_items(
        self,
        user_id: UUID,
        query: str,
        limit: int = 20,
    ) -> list[InventoryItem]:
        """
        Search items by name or description.

        Args:
            user_id: User ID
            query: Search query
            limit: Maximum results

        Returns:
            List of matching items
        """
        result = (
            self.client.table("inventory_items")
            .select("*")
            .eq("user_id", str(user_id))
            .ilike("name", f"%{query}%")
            .limit(limit)
            .execute()
        )

        items_data = result.data if result.data else []
        return [self._parse_item(item_data) for item_data in items_data]

    def _parse_item(self, item_data: dict) -> InventoryItem:
        """Parse item data from database to InventoryItem model."""
        return InventoryItem(
            id=UUID(item_data["id"]),
            user_id=UUID(item_data["user_id"]),
            household_id=UUID(item_data["household_id"]) if item_data.get("household_id") else None,
            name=item_data["name"],
            category=Category(item_data["category"]),
            purchase_date=datetime.fromisoformat(item_data["purchase_date"].replace("Z", "+00:00")).date(),
            purchase_value=Decimal(str(item_data["purchase_value"])),
            currency=item_data.get("currency", "USD"),
            has_warranty=item_data.get("has_warranty", False),
            warranty_expiration=(
                datetime.fromisoformat(item_data["warranty_expiration"].replace("Z", "+00:00")).date()
                if item_data.get("warranty_expiration")
                else None
            ),
            serial_number=item_data.get("serial_number"),
            item_photo_url=item_data.get("item_photo_url", ""),
            receipt_photo_url=item_data.get("receipt_photo_url", ""),
            created_at=datetime.fromisoformat(item_data["created_at"].replace("Z", "+00:00")),
            updated_at=datetime.fromisoformat(item_data["updated_at"].replace("Z", "+00:00")),
        )


# Singleton instance
item_service = ItemService()
