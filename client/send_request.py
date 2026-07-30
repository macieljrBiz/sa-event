"""
Step 1: Client script that sends a zip file to the main server.
Usage: python -m client.send_request <path_to_zip_file>
"""

import sys
import requests
from pathlib import Path


def send_zip_file(zip_path: str, server_url: str = "http://localhost:8000") -> str:
    """Send a zip file to the server and get UUID."""
    zip_path = Path(zip_path)

    # Validate zip file exists
    if not zip_path.exists():
        raise FileNotFoundError(f"Zip file not found: {zip_path}")

    if not zip_path.suffix.lower() == ".zip":
        raise ValueError(f"File must be a .zip file: {zip_path}")

    # Read zip file
    with open(zip_path, "rb") as f:
        zip_data = f.read()

    if not zip_data:
        raise ValueError(f"Zip file is empty: {zip_path}")

    print(f"Sending {zip_path.name} ({len(zip_data)} bytes) to {server_url}/upload")

    # Send POST request
    try:
        response = requests.post(
            f"{server_url}/upload",
            files={"file": (zip_path.name, zip_data, "application/zip")},
            timeout=30
        )
        response.raise_for_status()
    except requests.exceptions.RequestException as e:
        print(f"Error: Failed to send request - {e}")
        sys.exit(1)

    # Parse response
    try:
        result = response.json()
        uuid = result.get("uuid")
        status = result.get("status")
        message = result.get("message", "")

        if uuid:
            print(f"\n✓ Success!")
            print(f"  UUID: {uuid}")
            print(f"  Status: {status}")
            if message:
                print(f"  Message: {message}")
            return uuid
        else:
            print(f"✗ Error: {message or 'No UUID in response'}")
            sys.exit(1)
    except ValueError:
        print(f"✗ Error: Invalid JSON response - {response.text}")
        sys.exit(1)


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python -m client.send_request <path_to_zip_file> [server_url]")
        print("Example: python -m client.send_request example.zip http://localhost:8000")
        sys.exit(1)

    zip_file = sys.argv[1]
    server_url = sys.argv[2] if len(sys.argv) > 2 else "http://localhost:8000"

    uuid = send_zip_file(zip_file, server_url)
    print(f"\nYou can now query the API: http://localhost:8001/files/{uuid}")
