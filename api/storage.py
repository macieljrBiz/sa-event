import logging
from typing import List
from azure.storage.blob import BlobServiceClient, ContainerClient
from api.config import AZURE_STORAGE_CONNECTION_STRING, BLOB_CONTAINER_NAME

logger = logging.getLogger(__name__)


class AzureStorageManager:
    """Wrapper for Azure Blob Storage operations (Azurite-compatible)."""

    def __init__(self, connection_string: str = AZURE_STORAGE_CONNECTION_STRING):
        """Initialize blob service client."""
        try:
            self.client = BlobServiceClient.from_connection_string(connection_string)
            logger.info("BlobServiceClient initialized successfully")
        except Exception as e:
            logger.error(f"Failed to initialize BlobServiceClient: {e}")
            raise

    def create_container(self, container_name: str = BLOB_CONTAINER_NAME) -> bool:
        """Create container if it doesn't exist."""
        try:
            self.client.create_container(name=container_name)
            logger.info(f"Container '{container_name}' created")
            return True
        except Exception as e:
            if "ContainerAlreadyExists" in str(e):
                logger.info(f"Container '{container_name}' already exists")
                return True
            logger.error(f"Failed to create container '{container_name}': {e}")
            raise

    def upload_blob(
        self, 
        container_name: str, 
        blob_name: str, 
        data: bytes
    ) -> bool:
        """Upload blob to container."""
        try:
            blob_client = self.client.get_blob_client(
                container=container_name, 
                blob=blob_name
            )
            blob_client.upload_blob(data, overwrite=True)
            logger.info(f"Blob '{blob_name}' uploaded to container '{container_name}'")
            return True
        except Exception as e:
            logger.error(f"Failed to upload blob '{blob_name}': {e}")
            raise

    def list_blobs(self, container_name: str, prefix: str = "") -> List[str]:
        """List all blobs in container with optional prefix."""
        try:
            container_client = self.client.get_container_client(container_name)
            blobs = [
                blob.name 
                for blob in container_client.list_blobs(name_starts_with=prefix)
            ]
            logger.info(f"Found {len(blobs)} blobs in '{container_name}' with prefix '{prefix}'")
            return blobs
        except Exception as e:
            logger.error(f"Failed to list blobs in container '{container_name}': {e}")
            raise

    def delete_blob(self, container_name: str, blob_name: str) -> bool:
        """Delete a blob from container."""
        try:
            blob_client = self.client.get_blob_client(
                container=container_name, 
                blob=blob_name
            )
            blob_client.delete_blob()
            logger.info(f"Blob '{blob_name}' deleted from container '{container_name}'")
            return True
        except Exception as e:
            logger.error(f"Failed to delete blob '{blob_name}': {e}")
            raise

    def get_blob_content(self, container_name: str, blob_name: str) -> bytes:
        """Download blob content."""
        try:
            blob_client = self.client.get_blob_client(
                container=container_name, 
                blob=blob_name
            )
            return blob_client.download_blob().readall()
        except Exception as e:
            logger.error(f"Failed to get blob '{blob_name}': {e}")
            raise
