"""Storage service for Supabase Storage operations."""

import uuid
from typing import BinaryIO
from pathlib import Path

from supabase import create_client, Client
from fastapi import UploadFile, HTTPException, status

from app.config import settings


class StorageService:
    """Service for handling file uploads to Supabase Storage."""

    def __init__(self):
        """Initialize storage service with Supabase client."""
        self._client: Client | None = None
        self._bucket: str = settings.storage_bucket_images

    @property
    def client(self) -> Client:
        """Get Supabase client (lazy initialization)."""
        if self._client is None:
            self._client = create_client(
                settings.supabase_url,
                settings.supabase_service_role_key,
            )
        return self._client

    def _validate_file_type(self, content_type: str) -> None:
        """Validate file type (JPEG, PNG only)."""
        allowed_types = {"image/jpeg", "image/jpg", "image/png"}
        if content_type not in allowed_types:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Invalid file type. Allowed types: {', '.join(allowed_types)}",
            )

    def _validate_file_size(self, file_size: int, max_size_mb: int = 10) -> None:
        """Validate file size (max 10MB by default)."""
        max_size_bytes = max_size_mb * 1024 * 1024
        if file_size > max_size_bytes:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"File size exceeds maximum of {max_size_mb}MB",
            )

    def _generate_file_key(self, user_id: str, file_type: str) -> str:
        """Generate unique file key for storage."""
        file_id = uuid.uuid4()
        extension = "jpg" if file_type in ("image/jpeg", "image/jpg") else "png"
        return f"{user_id}/{file_id}.{extension}"

    async def upload_image(
        self,
        file: UploadFile,
        user_id: str,
        folder: str = "uploads",
    ) -> dict[str, str | int]:
        """
        Upload image to Supabase Storage.

        Args:
            file: Uploaded file
            user_id: User ID for folder organization
            folder: Optional folder name

        Returns:
            Dictionary with url, key, content_type, and size
        """
        # Validate file type
        content_type = file.content_type or "application/octet-stream"
        self._validate_file_type(content_type)

        # Read file content
        file_content = await file.read()
        file_size = len(file_content)

        # Validate file size
        self._validate_file_size(file_size)

        # Generate file key
        file_key = self._generate_file_key(user_id, content_type)
        if folder:
            file_key = f"{folder}/{file_key}"

        try:
            # Upload to Supabase Storage
            response = self.client.storage.from_(self._bucket).upload(
                path=file_key,
                file=file_content,
                file_options={"content-type": content_type, "upsert": "true"},
            )

            # Get public URL
            public_url = self.client.storage.from_(self._bucket).get_public_url(file_key)

            return {
                "url": public_url,
                "key": file_key,
                "content_type": content_type,
                "size": file_size,
            }
        except Exception as e:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=f"Failed to upload file: {str(e)}",
            )

    async def delete_image(self, file_key: str) -> None:
        """
        Delete image from Supabase Storage.

        Args:
            file_key: Storage key of the file to delete
        """
        try:
            self.client.storage.from_(self._bucket).remove([file_key])
        except Exception as e:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=f"Failed to delete file: {str(e)}",
            )

    def get_signed_url(self, file_key: str, expires_in: int = 3600) -> str:
        """
        Generate signed URL for private file access.

        Args:
            file_key: Storage key of the file
            expires_in: Expiration time in seconds (default 1 hour)

        Returns:
            Signed URL
        """
        try:
            response = self.client.storage.from_(self._bucket).create_signed_url(
                path=file_key,
                expires_in=expires_in,
            )
            return response.get("signedURL", "")
        except Exception as e:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=f"Failed to generate signed URL: {str(e)}",
            )

    def get_public_url(self, file_key: str) -> str:
        """
        Get public URL for file.

        Args:
            file_key: Storage key of the file

        Returns:
            Public URL
        """
        return self.client.storage.from_(self._bucket).get_public_url(file_key)


# Singleton instance
storage_service = StorageService()
