"""Receipt parsing service with abstract OCR interface."""

from abc import ABC, abstractmethod
from typing import Optional
from decimal import Decimal
from datetime import date

from app.services.models import ParsedReceipt, ReceiptMerchant, ReceiptLineItem, ReceiptTotals
from app.config import settings


class ReceiptParser(ABC):
    """Abstract base class for receipt parsers."""

    @abstractmethod
    async def parse(self, image_bytes: bytes, image_type: str) -> ParsedReceipt:
        """
        Parse receipt image and extract data.

        Args:
            image_bytes: Image file bytes
            image_type: Image MIME type (e.g., 'image/jpeg', 'image/png')

        Returns:
            Parsed receipt data

        Raises:
            Exception: If parsing fails
        """
        pass


class NoOpReceiptParser(ReceiptParser):
    """No-op receipt parser (placeholder implementation)."""

    async def parse(self, image_bytes: bytes, image_type: str) -> ParsedReceipt:
        """
        Parse receipt (placeholder - returns empty data).

        Args:
            image_bytes: Image file bytes (not used in NoOp)
            image_type: Image MIME type (not used in NoOp)

        Returns:
            Empty parsed receipt data
        """
        # Return empty receipt structure
        return ParsedReceipt(
            merchant=None,
            purchase_date=None,
            items=[],
            totals=ReceiptTotals(
                subtotal=None,
                tax=None,
                tax_rate=None,
                total=None,
                currency="USD",
            ),
            payment_method=None,
            raw_text=None,
            confidence=None,
        )


class ReceiptService:
    """Service for receipt parsing operations."""

    def __init__(self):
        """Initialize receipt service."""
        self._parser: ReceiptParser | None = None

    @property
    def parser(self) -> ReceiptParser:
        """Get receipt parser (lazy initialization)."""
        if self._parser is None:
            provider = settings.receipt_ocr_provider.lower()

            if provider == "none" or provider == "":
                self._parser = NoOpReceiptParser()
            # Future implementations:
            # elif provider == "google_vision":
            #     self._parser = GoogleVisionReceiptParser()
            # elif provider == "extractapi":
            #     self._parser = ExtractAPIReceiptParser()
            # elif provider == "aws_textract":
            #     self._parser = AWSTextractReceiptParser()
            # elif provider == "mindee":
            #     self._parser = MindeeReceiptParser()
            # elif provider == "openai_vision":
            #     self._parser = OpenAIVisionReceiptParser()
            else:
                # Default to NoOp if provider not recognized
                self._parser = NoOpReceiptParser()

        return self._parser

    async def parse_receipt(self, image_bytes: bytes, image_type: str) -> ParsedReceipt:
        """
        Parse receipt image and extract data.

        Args:
            image_bytes: Image file bytes
            image_type: Image MIME type

        Returns:
            Parsed receipt data

        Raises:
            Exception: If parsing fails
        """
        try:
            return await self.parser.parse(image_bytes, image_type)
        except Exception as e:
            # Re-raise with more context
            raise Exception(f"Receipt parsing failed: {str(e)}") from e


# Singleton instance
receipt_service = ReceiptService()
