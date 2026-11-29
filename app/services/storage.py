"""
Veyra Platform - Private Object Storage Service
Handles storage, checksum computation, and time-limited signed URL generation.
Never exposes permanent public URLs.
"""
import os
import hmac
import hashlib
import time
from pathlib import Path
from typing import BinaryIO, Tuple
from urllib.parse import urlencode

from app.config import settings

class StorageService:
    """
    Manages private object storage for medical X-ray binaries.
    
    In production: Backed by Amazon S3, Google Cloud Storage, or MinIO.
    In development/testing: Implements a secure local object store with
    cryptographic HMAC-SHA256 presigned URL signatures and TTL validation.
    """

    def __init__(self):
        self.provider = settings.STORAGE_PROVIDER
        self.secret_key = settings.SECRET_KEY.encode("utf-8")
        self.base_storage_dir = settings.LOCAL_STORAGE_DIR
        os.makedirs(self.base_storage_dir, exist_ok=True)

    def calculate_checksum(self, data: bytes) -> str:
        """Computes SHA-256 cryptographic digest of image payload."""
        return hashlib.sha256(data).hexdigest()

    def determine_bucket_for_category(self, category: str) -> str:
        """Directs files into logically isolated private buckets based on category."""
        category_lower = str(category).lower()
        if "clinical" in category_lower:
            return settings.STORAGE_BUCKET_CLINICAL
        elif "research" in category_lower:
            return settings.STORAGE_BUCKET_RESEARCH
        elif "reference" in category_lower or "educational" in category_lower:
            return settings.STORAGE_BUCKET_REFERENCE
        return settings.STORAGE_BUCKET_CLINICAL

    def build_object_key(self, category: str, subfolder: str, filename: str) -> str:
        """
        Builds a structured, collision-resistant object key.
        e.g. clinical/2026/11/a4f3...-wrist.dcm
        """
        year_month = time.strftime("%Y/%m")
        return f"{category.lower()}/{year_month}/{subfolder}/{filename}"

    def upload_file_bytes(
        self,
        bucket: str,
        object_key: str,
        data: bytes
    ) -> Tuple[int, str, str]:
        """
        Persists raw binary bytes into private object storage.
        Returns: (file_size_bytes, checksum_sha256, storage_uri)
        """
        checksum = self.calculate_checksum(data)
        file_size = len(data)
        
        # Local development / private filesystem storage
        file_path = self._object_path(bucket, object_key)
        file_path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        # Never overwrite an existing object; clean up a partial write on failure.
        fd = os.open(file_path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        try:
            with os.fdopen(fd, 'wb') as f:
                f.write(data)
        except BaseException:
            file_path.unlink(missing_ok=True)
            raise

        storage_uri = f"{self.provider}://{bucket}/{object_key}"
        return file_size, checksum, storage_uri

    def generate_presigned_download_url(
        self,
        bucket: str,
        object_key: str,
        expires_in_seconds: int | None = None
    ) -> dict:
        """
        Generates a cryptographically signed, short-lived download URL.
        Never exposes raw permanent storage URLs.
        """
        ttl = expires_in_seconds or settings.SIGNED_URL_EXPIRATION_SECONDS
        expires_at = int(time.time()) + ttl

        # Payload to sign: bucket:object_key:expires_at
        sign_payload = f"{bucket}:{object_key}:{expires_at}".encode("utf-8")
        signature = hmac.new(self.secret_key, sign_payload, hashlib.sha256).hexdigest()

        params = {
            "bucket": bucket,
            "key": object_key,
            "expires": expires_at,
            "sig": signature,
        }

        # Build endpoint URL (routed through protected media gateway)
        signed_url = f"{settings.API_V1_PREFIX}/xrays/media/download?{urlencode(params)}"
        
        return {
            "signed_url": signed_url,
            "expires_in_seconds": ttl,
            "expires_at_timestamp": expires_at,
            "http_method": "GET"
        }

    # Alias for convenience
    generate_presigned_url = generate_presigned_download_url

    def generate_presigned_upload_url(
        self,
        bucket: str,
        object_key: str,
        content_type: str,
        expires_in_seconds: int | None = None
    ) -> dict:
        """
        Generates a short-lived URL allowing direct pre-authorized upload
        to private object storage without touching application server RAM.
        """
        ttl = expires_in_seconds or settings.SIGNED_URL_EXPIRATION_SECONDS
        expires_at = int(time.time()) + ttl

        sign_payload = f"PUT:{bucket}:{object_key}:{content_type}:{expires_at}".encode("utf-8")
        signature = hmac.new(self.secret_key, sign_payload, hashlib.sha256).hexdigest()

        params = {
            "bucket": bucket,
            "key": object_key,
            "content_type": content_type,
            "expires": expires_at,
            "sig": signature,
        }

        signed_url = f"{settings.API_V1_PREFIX}/xrays/media/upload?{urlencode(params)}"

        return {
            "signed_upload_url": signed_url,
            "expires_in_seconds": ttl,
            "expires_at_timestamp": expires_at,
            "http_method": "PUT",
            "required_headers": {
                "Content-Type": content_type
            }
        }

    def verify_download_signature(self, bucket: str, object_key: str, expires_at: int, signature: str) -> bool:
        """Validates that a download token is valid and unexpired."""
        current_time = int(time.time())
        if current_time > expires_at:
            return False  # Expired

        expected_payload = f"{bucket}:{object_key}:{expires_at}".encode("utf-8")
        expected_sig = hmac.new(self.secret_key, expected_payload, hashlib.sha256).hexdigest()

        return hmac.compare_digest(expected_sig, signature)

    def retrieve_file_bytes(self, bucket: str, object_key: str) -> bytes:
        """Reads file payload from private storage."""
        file_path = self._object_path(bucket, object_key)
        
        if not os.path.exists(file_path):
            raise FileNotFoundError(f"Object {object_key} not found in bucket {bucket}")

        with open(file_path, "rb") as f:
            return f.read()

    def _object_path(self, bucket: str, object_key: str) -> Path:
        root = Path(self.base_storage_dir).resolve()
        if not bucket or Path(bucket).name != bucket or bucket in ('.', '..'):
            raise ValueError('Invalid private bucket.')
        directory = (root / bucket).resolve()
        path = (directory / object_key).resolve()
        if directory.parent != root or directory not in path.parents:
            raise ValueError('Invalid private storage reference.')
        return path

    def discard_new_object(self, bucket: str, object_key: str) -> None:
        """Compensate for a failed DB transaction, only on its newly generated object key."""
        self._object_path(bucket, object_key).unlink(missing_ok=True)

storage_service = StorageService()
