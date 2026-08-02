import uuid

import httpx

from app.config import get_settings

# httpx's default timeout is 5s total, which real screenshot uploads (up to
# the 10MB limit enforced in the upload route) can easily exceed on an
# ordinary connection -- that was surfacing as an unhandled ReadTimeout/500.
_TIMEOUT = httpx.Timeout(30.0)


class SupabaseStorageClient:
    def __init__(self):
        settings = get_settings()
        self._base_url = settings.supabase_url.rstrip("/")
        self._bucket = settings.supabase_storage_bucket
        self._headers = {
            "Authorization": f"Bearer {settings.supabase_service_role_key}",
            "apikey": settings.supabase_service_role_key,
        }

    def build_path(self, user_id: str, filename: str) -> str:
        ext = filename.rsplit(".", 1)[-1] if "." in filename else "jpg"
        return f"{user_id}/{uuid.uuid4()}.{ext}"

    async def upload(self, path: str, content: bytes, content_type: str) -> str:
        url = f"{self._base_url}/storage/v1/object/{self._bucket}/{path}"
        async with httpx.AsyncClient(timeout=_TIMEOUT) as client:
            response = await client.post(
                url, content=content, headers={**self._headers, "Content-Type": content_type}
            )
            response.raise_for_status()
        return path

    async def create_signed_url(self, path: str, expires_in: int = 3600) -> str:
        url = f"{self._base_url}/storage/v1/object/sign/{self._bucket}/{path}"
        async with httpx.AsyncClient(timeout=_TIMEOUT) as client:
            response = await client.post(url, json={"expiresIn": expires_in}, headers=self._headers)
            response.raise_for_status()
            signed_path = response.json()["signedURL"]
        return f"{self._base_url}/storage/v1{signed_path}"

    async def download(self, path: str) -> bytes:
        url = f"{self._base_url}/storage/v1/object/{self._bucket}/{path}"
        async with httpx.AsyncClient(timeout=_TIMEOUT) as client:
            response = await client.get(url, headers=self._headers)
            response.raise_for_status()
        return response.content

    async def delete(self, path: str) -> None:
        url = f"{self._base_url}/storage/v1/object/{self._bucket}"
        async with httpx.AsyncClient(timeout=_TIMEOUT) as client:
            response = await client.request("DELETE", url, json={"prefixes": [path]}, headers=self._headers)
            response.raise_for_status()


storage_client = SupabaseStorageClient()
