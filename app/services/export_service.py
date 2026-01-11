"""Export service for CSV, JSON, PDF generation and shareable links."""

import csv
import io
import json
import uuid
from datetime import datetime, timedelta
from typing import Optional
from uuid import UUID
from decimal import Decimal

from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer
from supabase import create_client, Client

from app.config import settings
from app.services.models import (
    SharedInventoryResponse,
    SharedItem,
    ShareResponse,
    WarrantyStatus,
    Category,
)
from app.services.item_service import item_service
from app.services.entitlement_service import entitlement_service
from app.services.user_service import user_service
from app.exceptions import NotFoundError, FeatureNotAvailableError


class ExportService:
    """Service for exporting inventory data."""

    def __init__(self):
        """Initialize export service."""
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

    async def export_csv(self, user_id: UUID) -> bytes:
        """
        Export inventory as CSV.

        Args:
            user_id: User ID

        Returns:
            CSV file bytes
        """
        # Get all items
        items_result = (
            self.client.table("inventory_items")
            .select("*")
            .eq("user_id", str(user_id))
            .order("created_at", desc=False)
            .execute()
        )

        items = items_result.data if items_result.data else []

        # Create CSV
        output = io.StringIO()
        writer = csv.writer(output)

        # Write header
        writer.writerow([
            "Name",
            "Category",
            "Purchase Date",
            "Purchase Value",
            "Currency",
            "Has Warranty",
            "Warranty Expiration",
            "Serial Number",
        ])

        # Write rows
        for item in items:
            writer.writerow([
                item.get("name", ""),
                item.get("category", ""),
                item.get("purchase_date", ""),
                item.get("purchase_value", ""),
                item.get("currency", "USD"),
                item.get("has_warranty", False),
                item.get("warranty_expiration", ""),
                item.get("serial_number", ""),
            ])

        return output.getvalue().encode("utf-8")

    async def export_json(self, user_id: UUID) -> bytes:
        """
        Export inventory as JSON.

        Args:
            user_id: User ID

        Returns:
            JSON file bytes
        """
        # Get all items
        items_result = (
            self.client.table("inventory_items")
            .select("*")
            .eq("user_id", str(user_id))
            .order("created_at", desc=False)
            .execute()
        )

        items = items_result.data if items_result.data else []

        # Convert to JSON
        json_data = json.dumps(items, indent=2, default=str)
        return json_data.encode("utf-8")

    async def export_pdf(self, user_id: UUID) -> bytes:
        """
        Export inventory as PDF (Pro feature).

        Args:
            user_id: User ID

        Returns:
            PDF file bytes

        Raises:
            FeatureNotAvailableError: If user doesn't have PDF export feature
        """
        # Check entitlement
        export_pdf_value = await entitlement_service.get_feature_value(user_id, "export_pdf")
        if export_pdf_value != "true":
            raise FeatureNotAvailableError(
                "export_pdf",
                "PDF export is only available for Pro users",
            )

        # Get user profile
        profile = await user_service.get_profile(user_id)
        if not profile:
            raise NotFoundError("User profile", str(user_id))

        # Get all items
        items_result = (
            self.client.table("inventory_items")
            .select("*")
            .eq("user_id", str(user_id))
            .order("created_at", desc=False)
            .execute()
        )

        items = items_result.data if items_result.data else []

        # Create PDF
        buffer = io.BytesIO()
        doc = SimpleDocTemplate(buffer, pagesize=letter)
        story = []

        # Styles
        styles = getSampleStyleSheet()
        title_style = ParagraphStyle(
            "CustomTitle",
            parent=styles["Heading1"],
            fontSize=24,
            textColor=colors.HexColor("#1a1a1a"),
            spaceAfter=30,
        )

        # Title
        story.append(Paragraph(f"Inventory Report - {profile.name}", title_style))
        story.append(Spacer(1, 0.2 * inch))

        # Date
        date_text = f"Generated: {datetime.now().strftime('%B %d, %Y')}"
        story.append(Paragraph(date_text, styles["Normal"]))
        story.append(Spacer(1, 0.3 * inch))

        # Table data
        table_data = [["Name", "Category", "Purchase Date", "Value", "Warranty"]]

        for item in items:
            warranty = ""
            if item.get("has_warranty"):
                expiry = item.get("warranty_expiration", "")
                warranty = expiry if expiry else "Active"

            table_data.append([
                item.get("name", ""),
                item.get("category", ""),
                item.get("purchase_date", ""),
                f"{item.get('currency', 'USD')} {item.get('purchase_value', 0)}",
                warranty,
            ])

        # Create table
        table = Table(table_data, colWidths=[2 * inch, 1.5 * inch, 1.2 * inch, 1.2 * inch, 1.1 * inch])
        table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.grey),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
                    ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, 0), 12),
                    ("BOTTOMPADDING", (0, 0), (-1, 0), 12),
                    ("BACKGROUND", (0, 1), (-1, -1), colors.beige),
                    ("GRID", (0, 0), (-1, -1), 1, colors.black),
                ]
            )
        )

        story.append(table)

        # Build PDF
        doc.build(story)
        buffer.seek(0)
        return buffer.read()

    async def create_share_link(
        self,
        user_id: UUID,
        expires_in_days: Optional[int] = 30,
        include_values: bool = True,
        include_photos: bool = True,
    ) -> ShareResponse:
        """
        Create shareable link for inventory (Pro feature).

        Args:
            user_id: User ID
            expires_in_days: Expiration days (None for permanent)
            include_values: Include purchase values
            include_photos: Include photos

        Returns:
            Share response with token and URL

        Raises:
            FeatureNotAvailableError: If user doesn't have share feature
        """
        # Check entitlement
        export_share_value = await entitlement_service.get_feature_value(user_id, "export_share")
        if export_share_value != "true":
            raise FeatureNotAvailableError(
                "export_share",
                "Shareable links are only available for Pro users",
            )

        # Generate token
        share_token = str(uuid.uuid4())

        # Calculate expiration
        expires_at = None
        if expires_in_days:
            expires_at = datetime.utcnow() + timedelta(days=expires_in_days)

        # Create share record
        self.client.table("inventory_shares").insert(
            {
                "user_id": str(user_id),
                "share_token": share_token,
                "include_values": include_values,
                "include_photos": include_photos,
                "expires_at": expires_at.isoformat() if expires_at else None,
            }
        ).execute()

        share_url = f"{settings.app_url}/share/{share_token}"

        return ShareResponse(
            share_token=share_token,
            share_url=share_url,
            expires_at=expires_at,
        )

    async def get_shared_inventory(self, share_token: str) -> SharedInventoryResponse:
        """
        Get shared inventory by token (public endpoint).

        Args:
            share_token: Share token

        Returns:
            Shared inventory response

        Raises:
            NotFoundError: If share token not found or expired
        """
        # Get share record
        share_result = (
            self.client.table("inventory_shares")
            .select("*, user_profiles(*)")
            .eq("share_token", share_token)
            .single()
            .execute()
        )

        if not share_result.data:
            raise NotFoundError("Share link", share_token)

        share_data = share_result.data

        # Check expiration
        if share_data.get("expires_at"):
            expires_at = datetime.fromisoformat(share_data["expires_at"].replace("Z", "+00:00"))
            if datetime.utcnow() > expires_at:
                raise NotFoundError("Share link", "expired")

        user_id = share_data["user_id"]
        include_values = share_data.get("include_values", True)
        include_photos = share_data.get("include_photos", True)

        # Get user profile
        user_profile = share_data.get("user_profiles", {})
        owner_name = user_profile.get("name", "Unknown")

        # Get items
        items_result = (
            self.client.table("inventory_items")
            .select("*")
            .eq("user_id", user_id)
            .order("created_at", desc=False)
            .execute()
        )

        items_data = items_result.data if items_result.data else []

        # Convert to shared items
        shared_items = []
        total_value = Decimal("0")

        today = date.today()

        for item_data in items_data:
            # Calculate warranty status
            warranty_status = WarrantyStatus.none
            if item_data.get("has_warranty") and item_data.get("warranty_expiration"):
                expiry_date = datetime.fromisoformat(
                    item_data["warranty_expiration"].replace("Z", "+00:00")
                ).date()
                if expiry_date < today:
                    warranty_status = WarrantyStatus.expired
                elif expiry_date <= today + timedelta(days=30):
                    warranty_status = WarrantyStatus.expiring
                else:
                    warranty_status = WarrantyStatus.active

            purchase_value = None
            if include_values:
                purchase_value = Decimal(str(item_data.get("purchase_value", 0)))
                total_value += purchase_value

            shared_items.append(
                SharedItem(
                    name=item_data.get("name", ""),
                    category=Category(item_data.get("category", "Other")),
                    purchase_date=(
                        datetime.fromisoformat(item_data["purchase_date"].replace("Z", "+00:00")).date()
                        if item_data.get("purchase_date")
                        else None
                    ),
                    purchase_value=purchase_value,
                    item_photo_url=item_data.get("item_photo_url") if include_photos else None,
                    warranty_status=warranty_status,
                )
            )

        # Update views count
        views_count = share_data.get("views_count", 0)
        self.client.table("inventory_shares").update(
            {"views_count": views_count + 1}
        ).eq("id", share_data["id"]).execute()

        return SharedInventoryResponse(
            owner_name=owner_name,
            created_at=datetime.fromisoformat(share_data["created_at"].replace("Z", "+00:00")),
            items=shared_items,
            total_items=len(shared_items),
            total_value=total_value if include_values else None,
        )


# Singleton instance
export_service = ExportService()
