"""
Step 3: FastAPI server that receives UUID and lists files from blob storage.
"""

import logging
from typing import List, Optional

from fastapi import FastAPI, HTTPException, Path
from fastapi.responses import JSONResponse
from pydantic import BaseModel

from api.config import AZURE_STORAGE_CONNECTION_STRING, BLOB_CONTAINER_NAME
from api.storage import AzureStorageManager

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Initialize FastAPI app
app = FastAPI(title="File Listing API", version="0.1.0")

# Initialize storage manager
storage_manager = None


class CallbackRequest(BaseModel):
    """Request model for callback endpoint."""
    status: str
    message: Optional[str] = None


class FileListResponse(BaseModel):
    """Response model for file listing."""
    uuid: str
    file_count: int
    files: List[str]
    status: str


@app.on_event("startup")
async def startup_event():
    """Initialize storage manager on startup."""
    global storage_manager
    try:
        storage_manager = AzureStorageManager(AZURE_STORAGE_CONNECTION_STRING)
        storage_manager.create_container(BLOB_CONTAINER_NAME)
        logger.info("API server initialized - storage manager ready")
    except Exception as e:
        logger.error(f"Failed to initialize storage: {e}")
        raise


@app.post("/callback/{uuid}")
async def receive_callback(
    uuid: str = Path(..., description="UUID from Step 2 server"),
    request: CallbackRequest = None
) -> JSONResponse:
    """
    Receive callback from Step 2 server with UUID.
    Logs the notification and lists files.
    """
    try:
        logger.info(f"Received callback for UUID: {uuid}")
        if request:
            logger.info(f"Callback status: {request.status}, message: {request.message}")

        # List files for this UUID
        files = storage_manager.list_blobs(BLOB_CONTAINER_NAME, prefix=f"{uuid}/")
        
        if not files:
            logger.warning(f"No files found for UUID: {uuid}")
            return JSONResponse(
                status_code=404,
                content={
                    "uuid": uuid,
                    "status": "not_found",
                    "message": f"No files found for UUID {uuid}",
                    "file_count": 0,
                    "files": []
                }
            )

        logger.info(f"Found {len(files)} files for UUID {uuid}")
        
        return JSONResponse(
            status_code=200,
            content={
                "uuid": uuid,
                "status": "success",
                "message": f"Retrieved {len(files)} files",
                "file_count": len(files),
                "files": files
            }
        )

    except Exception as e:
        logger.error(f"Error processing callback: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Server error: {str(e)}")


@app.get("/files/{uuid}", response_model=FileListResponse)
async def list_files(uuid: str = Path(..., description="UUID to list files for")) -> FileListResponse:
    """
    List all files stored for a given UUID.
    """
    try:
        logger.info(f"Listing files for UUID: {uuid}")

        # List files with UUID prefix
        files = storage_manager.list_blobs(BLOB_CONTAINER_NAME, prefix=f"{uuid}/")

        if not files:
            logger.warning(f"No files found for UUID: {uuid}")
            raise HTTPException(
                status_code=404,
                detail=f"No files found for UUID: {uuid}"
            )

        logger.info(f"Found {len(files)} files for UUID {uuid}")

        return FileListResponse(
            uuid=uuid,
            file_count=len(files),
            files=files,
            status="success"
        )

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error listing files: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Server error: {str(e)}")


@app.get("/health")
async def health_check() -> JSONResponse:
    """Health check endpoint."""
    return JSONResponse(
        status_code=200,
        content={"status": "healthy", "service": "file-listing-api"}
    )


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8001)
