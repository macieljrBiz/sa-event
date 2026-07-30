"""
Step 2: Main server that receives zip file, decompresses, uploads to storage, and calls API.
"""

import logging
import zipfile
import shutil
import uuid
from io import BytesIO
from pathlib import Path
from typing import Optional

import requests
from fastapi import FastAPI, UploadFile, File, HTTPException
from fastapi.responses import JSONResponse

from server.config import AZURE_STORAGE_CONNECTION_STRING, BLOB_CONTAINER_NAME, API_ENDPOINT, TEMP_UPLOAD_DIR
from api.storage import AzureStorageManager

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Initialize FastAPI app
app = FastAPI(title="Zip Processor Server", version="0.1.0")

# Initialize storage manager
storage_manager = None


@app.on_event("startup")
async def startup_event():
    """Initialize storage manager and container on startup."""
    global storage_manager
    try:
        storage_manager = AzureStorageManager(AZURE_STORAGE_CONNECTION_STRING)
        storage_manager.create_container(BLOB_CONTAINER_NAME)
        logger.info("Storage manager initialized and container ready")
    except Exception as e:
        logger.error(f"Failed to initialize storage: {e}")
        raise


@app.post("/upload")
async def upload_zip(file: UploadFile = File(...)) -> JSONResponse:
    """
    Receive zip file, generate UUID folder, decompress files, upload to storage,
    and call API with UUID.
    """
    temp_zip_path = None
    extract_dir = None

    try:
        # Validate file
        if not file.filename.endswith(".zip"):
            raise HTTPException(status_code=400, detail="File must be a ZIP archive")

        # Read file content
        content = await file.read()
        if not content:
            raise HTTPException(status_code=400, detail="File is empty")

        logger.info(f"Received file: {file.filename} ({len(content)} bytes)")

        # Generate UUID for this upload
        upload_uuid = str(uuid.uuid4())
        logger.info(f"Generated UUID: {upload_uuid}")

        # Save zip to temp location
        temp_zip_path = TEMP_UPLOAD_DIR / f"{upload_uuid}.zip"
        with open(temp_zip_path, "wb") as f:
            f.write(content)
        logger.info(f"Saved temp zip to {temp_zip_path}")

        # Extract zip and validate
        extract_dir = TEMP_UPLOAD_DIR / upload_uuid
        extract_dir.mkdir(exist_ok=True)

        try:
            with zipfile.ZipFile(temp_zip_path, "r") as zip_ref:
                zip_ref.extractall(extract_dir)
        except zipfile.BadZipFile:
            raise HTTPException(status_code=400, detail="Invalid ZIP file format")

        # Count extracted files
        extracted_files = list(extract_dir.rglob("*"))
        extracted_files = [f for f in extracted_files if f.is_file()]
        if not extracted_files:
            raise HTTPException(status_code=400, detail="ZIP file contains no files")

        logger.info(f"Extracted {len(extracted_files)} files from ZIP")

        # Upload files to blob storage
        uploaded_files = []
        for file_path in extracted_files:
            relative_path = file_path.relative_to(extract_dir)
            blob_path = f"{upload_uuid}/{relative_path}".replace("\\", "/")

            with open(file_path, "rb") as f:
                file_content = f.read()
            
            storage_manager.upload_blob(BLOB_CONTAINER_NAME, blob_path, file_content)
            uploaded_files.append(blob_path)
            logger.info(f"Uploaded {blob_path}")

        # Call API with UUID
        api_response = await call_api_with_uuid(upload_uuid)
        if not api_response.get("success"):
            logger.warning(f"API call returned non-success status: {api_response}")

        # Prepare response
        return JSONResponse(
            status_code=200,
            content={
                "uuid": upload_uuid,
                "status": "success",
                "message": f"Processed {len(uploaded_files)} files",
                "files_uploaded": len(uploaded_files),
                "api_response": api_response
            }
        )

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Unexpected error: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Server error: {str(e)}")

    finally:
        # Cleanup temp files
        if temp_zip_path and temp_zip_path.exists():
            temp_zip_path.unlink()
            logger.info(f"Cleaned up temp zip: {temp_zip_path}")
        
        if extract_dir and extract_dir.exists():
            shutil.rmtree(extract_dir)
            logger.info(f"Cleaned up extract directory: {extract_dir}")


async def call_api_with_uuid(upload_uuid: str) -> dict:
    """Call API (Step 3) with UUID to notify it of the upload."""
    try:
        api_url = f"{API_ENDPOINT}/callback/{upload_uuid}"
        logger.info(f"Calling API: {api_url}")

        response = requests.post(
            api_url,
            json={"status": "success", "message": f"Files uploaded for UUID {upload_uuid}"},
            timeout=10
        )
        response.raise_for_status()

        result = response.json()
        logger.info(f"API response: {result}")
        return {"success": True, "api_status": result.get("status"), "api_message": result.get("message")}

    except requests.exceptions.RequestException as e:
        logger.error(f"Failed to call API: {e}")
        return {"success": False, "error": str(e)}


@app.get("/health")
async def health_check() -> JSONResponse:
    """Health check endpoint."""
    return JSONResponse(status_code=200, content={"status": "healthy", "service": "zip-processor-server"})


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
