# ZIP Processor with Azure Storage Integration

A minimal sample demonstrating a 3-step workflow: **Client → Main Server → API** for uploading zip files, decompressing them, storing in Azure Blob Storage (via Azurite), and retrieving file listings.

## Architecture Overview

```
┌─────────────────┐
│  Step 1: Client │  Sends POST with zip file
└────────┬────────┘
         │
         ↓
┌─────────────────────────┐
│ Step 2: Main Server     │  Receives zip, generates UUID,
│ (Port 8000)             │  decompresses, uploads to storage,
└────────┬────────────────┘  calls API
         │
         ├─→ Azure Storage (Azurite) → Stores files in {uuid}/ path
         │
         ↓
┌─────────────────────────┐
│ Step 3: API Server      │  Lists files for UUID
│ (Port 8001)             │
└─────────────────────────┘
```

## Prerequisites

- **Docker & Docker Compose** — for local Azurite emulation
- **Python 3.14** — for running scripts and FastAPI servers
- **uv** — package manager (installed via pip if needed)

## Quick Start

### 1. Setup

Clone and prepare the project:

```bash
cd sa-event
cp .env.example .env
```

### 2. Start Services

Start Azurite, main server (Step 2), and API server (Step 3):

```bash
docker-compose up -d
```

Wait for Azurite to be healthy (~10 seconds):

```bash
docker-compose ps
```

All services should show "healthy" or "running".

### 3. Send a ZIP File

In a new terminal, send the example zip file:

```bash
cd sa-event
uv run python client/send_request.py example.zip
```

Expected output:

```
Sending example.zip (XXX bytes) to http://localhost:8000/upload

✓ Success!
  UUID: 550e8400-e29b-41d4-a716-446655440000
  Status: success
  Message: Processed 3 files

You can now query the API: http://localhost:8001/files/550e8400-e29b-41d4-a716-446655440000
```

### 4. Query the Files

List files stored for the UUID:

```bash
curl http://localhost:8001/files/550e8400-e29b-41d4-a716-446655440000
```

Expected response:

```json
{
  "uuid": "550e8400-e29b-41d4-a716-446655440000",
  "file_count": 3,
  "files": [
    "550e8400-e29b-41d4-a716-446655440000/file1.txt",
    "550e8400-e29b-41d4-a716-446655440000/file2.txt",
    "550e8400-e29b-41d4-a716-446655440000/data.json"
  ],
  "status": "success"
}
```

## Project Structure

```
sa-event/
├── pyproject.toml                # Python 3.14 project config, minimal dependencies
├── Dockerfile                    # Python 3.14 container image
├── docker-compose.yml            # Azurite + service orchestration
├── .env.example                  # Environment configuration template
├── example.zip                   # Sample ZIP for testing
├── README.md                     # This file
│
├── client/
│   └── send_request.py          # (Step 1) Sends POST with zip file to main server
│
├── server/
│   ├── __init__.py
│   ├── config.py                # Configuration (Azure Storage, API endpoint)
│   └── main.py                  # (Step 2) FastAPI: receives zip, uploads to storage, calls API
│
└── api/
    ├── __init__.py
    ├── config.py                # API configuration
    ├── storage.py               # Azure Blob Storage wrapper (Azurite-compatible)
    └── app.py                   # (Step 3) FastAPI: lists files by UUID
```

## Detailed Workflow

### Step 1: Client sends ZIP

```bash
uv run python client/send_request.py <path_to_zip>
```

- Reads zip file
- POSTs to `http://localhost:8000/upload` with multipart/form-data
- Displays returned UUID

### Step 2: Main Server processes ZIP

**Receives** `/upload` POST with zip file

**Actions:**
1. Validate zip format (reject if empty or malformed)
2. Generate UUID for this batch
3. Extract files to temp directory
4. Upload each file to blob storage under `{uuid}/` prefix
5. POST callback to API (Step 3) with UUID
6. Clean up temp files
7. Return UUID + status to client

**Response:**

```json
{
  "uuid": "550e8400-e29b-41d4-a716-446655440000",
  "status": "success",
  "message": "Processed 3 files",
  "files_uploaded": 3,
  "api_response": {
    "success": true,
    "api_status": "success",
    "api_message": "Retrieved 3 files"
  }
}
```

### Step 3: API lists files

**Receives** `/callback/{uuid}` POST from Step 2

**Actions:**
1. Log the notification
2. Query blob storage for files with prefix `{uuid}/`
3. Return file list

**Also provides** `GET /files/{uuid}` for direct queries:

```bash
curl http://localhost:8001/files/{uuid}
```

## Configuration

### Environment Variables (.env)

Copy `.env.example` to `.env` and adjust:

```bash
# Azure Storage (Azurite emulation)
AZURE_STORAGE_CONNECTION_STRING=DefaultEndpointsProtocol=http;AccountName=devstoreaccount1;AccountKey=devstorekey1==;BlobEndpoint=http://127.0.0.1:10000/devstoreaccount1;

# API endpoint (for Step 2 to reach Step 3)
API_ENDPOINT=http://localhost:8001

# Blob container name
BLOB_CONTAINER_NAME=uploads

# Service ports
SERVER_PORT=8000
API_PORT=8001
```

### Azure Storage Connection (Real Azure)

To use real Azure Blob Storage instead of Azurite:

1. Create a storage account in Azure
2. Get connection string from Azure Portal
3. Update `.env`:

```bash
AZURE_STORAGE_CONNECTION_STRING=DefaultEndpointsProtocol=https;AccountName=youraccountname;AccountKey=...;EndpointSuffix=core.windows.net
```

Note: Real Azure requires authentication and incurs costs.

## API Endpoints

### Main Server (Step 2)

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/upload` | POST | Upload zip file; returns UUID |
| `/health` | GET | Health check |

### API Server (Step 3)

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/files/{uuid}` | GET | List files for UUID |
| `/callback/{uuid}` | POST | Receive callback from Step 2 |
| `/health` | GET | Health check |

## Error Handling

### Client Errors (HTTP 4xx)

| Status | Cause | Solution |
|--------|-------|----------|
| 400 | Empty or non-ZIP file | Verify zip file is valid and not empty |
| 400 | Malformed ZIP | Use standard zip format (test with `unzip -t file.zip`) |
| 404 | Server unreachable | Ensure Main Server is running (`docker-compose ps`) |
| 500 | Internal error | Check server logs: `docker-compose logs server` |

### API Errors

| Status | Cause | Solution |
|--------|-------|----------|
| 404 | UUID not found in storage | Verify UUID was returned from Step 2 |
| 500 | Storage unreachable | Check Azurite: `docker-compose logs azurite` |

## Troubleshooting

### Services not starting

```bash
docker-compose logs
docker-compose logs azurite
docker-compose logs server
docker-compose logs api
```

### Azurite health check failing

Azurite may take 10+ seconds to be ready. Wait and check again:

```bash
docker-compose ps
docker-compose exec azurite curl -f http://localhost:10000/devstoreaccount1/health
```

### Files not appearing in storage

1. Check Main Server logs for errors: `docker-compose logs server`
2. Verify zip file is valid: `python -m zipfile -l example.zip`
3. Ensure blob container exists: `docker-compose exec azurite` (then check with Azure Storage Explorer)

### API returns "No files found"

1. Verify UUID from Step 2 response
2. Check blob container has files: `docker-compose logs api`
3. Try direct blob query with Azure Storage Explorer

### Docker container exits immediately

1. Check Python version: `python --version` (needs 3.14+)
2. Check uv installation: `uv --version`
3. Check dependencies: `uv sync`

## Testing End-to-End

### Test Script

```bash
#!/bin/bash
# Cleanup and restart
docker-compose down -v
docker-compose up -d
sleep 15

# Send example.zip
echo "Sending ZIP..."
UUID=$(uv run python client/send_request.py example.zip | grep "UUID:" | awk '{print $2}')
echo "Received UUID: $UUID"

# Query API
echo "Querying files..."
curl http://localhost:8001/files/$UUID

echo "✓ Test complete"
```

## Cleanup

### Stop services

```bash
docker-compose down
```

### Stop and remove volumes (full cleanup)

```bash
docker-compose down -v
```

This removes Azurite data too.

## Dependencies

Minimal set (locked in `pyproject.toml`):

- **fastapi** — Web framework
- **uvicorn** — ASGI server
- **azure-storage-blob** — Azure SDK for blob operations
- **requests** — HTTP client
- **python-dotenv** — Environment variable management

No additional dependencies needed; all pinned to stable versions.

## Development

### Add new dependencies

```bash
uv add <package_name>
```

### Run locally without Docker

```bash
# Terminal 1: Azurite
docker run -p 10000:10000 mcr.microsoft.com/azure-storage/azurite:latest

# Terminal 2: Main Server
uv run python -m uvicorn server.main:app --host 0.0.0.0 --port 8000 --reload

# Terminal 3: API Server
uv run python -m uvicorn api.app:app --host 0.0.0.0 --port 8001 --reload

# Terminal 4: Client
uv run python client/send_request.py example.zip
```

### Async Callback (Advanced)

Current implementation blocks and waits for API response. To make async:

Replace in `server/main.py`:

```python
api_response = await call_api_with_uuid(upload_uuid)
```

With:

```python
asyncio.create_task(call_api_with_uuid(upload_uuid))
api_response = {"success": True, "message": "Async callback queued"}
```

Note: This returns immediately; the API call happens in background.

## Notes

- **Local Emulation**: Azurite provides realistic local testing without Azure credentials
- **No Authentication**: This sample uses emulated storage (dev keys); production needs real Azure auth
- **File Limits**: Demo tested with files < 100 MB; adjust in code for larger uploads
- **Persistence**: Azurite data is ephemeral; survives `docker-compose restart` but not `down -v`

## Next Steps

1. **Real Azure**: Swap Azurite connection string for real Azure Storage
2. **Authentication**: Add Entra ID / Managed Identity for production
3. **Async Processing**: Make API callback fire-and-forget with background queue
4. **Monitoring**: Add Application Insights instrumentation
5. **Validation**: Add file type/size/count restrictions
6. **Retry Logic**: Implement exponential backoff for API calls

7. ---

## License

> ⚠️ **SAMPLE CODE — NOT FOR PRODUCTION USE**
>
> This repository contains **demonstration and educational sample code only**.
> It is provided strictly to illustrate a concept and **must not be used in
> production systems, commercial applications, or any environment where
> reliability, security, or data integrity is required.**
>
> The code has **no warranty of any kind** — no guarantees of correctness,
> security, performance, or fitness for a particular purpose.
> It may contain bugs, security vulnerabilities, and incomplete error handling
> that are intentionally left out of scope for a sample.
>
> **Use at your own risk. The authors accept no liability for any damages,
> data loss, or security incidents arising from the use of this code.**

This sample is licensed under the [MIT License](LICENSE).
