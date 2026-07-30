import os
from pathlib import Path

# Azure Storage
AZURE_STORAGE_CONNECTION_STRING = os.getenv(
    "AZURE_STORAGE_CONNECTION_STRING",
    "DefaultEndpointsProtocol=http;AccountName=devstoreaccount1;AccountKey=devstorekey1==;BlobEndpoint=http://127.0.0.1:10000/devstoreaccount1;"
)

BLOB_CONTAINER_NAME = os.getenv("BLOB_CONTAINER_NAME", "uploads")

# API Endpoint
API_ENDPOINT = os.getenv("API_ENDPOINT", "http://localhost:8001")

# Upload handling
TEMP_UPLOAD_DIR = Path("/tmp/uploads")
TEMP_UPLOAD_DIR.mkdir(exist_ok=True, parents=True)

# Server
SERVER_PORT = int(os.getenv("SERVER_PORT", 8000))
