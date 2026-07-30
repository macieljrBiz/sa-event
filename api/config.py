import os

# Azure Storage
AZURE_STORAGE_CONNECTION_STRING = os.getenv(
    "AZURE_STORAGE_CONNECTION_STRING",
    "DefaultEndpointsProtocol=http;AccountName=devstoreaccount1;AccountKey=devstorekey1==;BlobEndpoint=http://127.0.0.1:10000/devstoreaccount1;"
)

BLOB_CONTAINER_NAME = os.getenv("BLOB_CONTAINER_NAME", "uploads")

# API
API_PORT = int(os.getenv("API_PORT", 8001))
