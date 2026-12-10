import json
import os
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass
from typing import Any, Dict, List, Optional, Tuple

REQUEST_TIMEOUT_SECONDS = 120
DEFAULT_MEDIA_BASE_URL = "/media"
EDITOR_KEY_HEADER = "rusty-blogger-post-editor-key"
SITES_ENVIRONMENT_VARIABLE = "RUSTY_BLOGGER_SITES"
SITE_URL_KEY = "site"
EDITOR_KEY_KEY = "editorKey"
MEDIA_BASE_URL_KEY = "mediaBaseUrl"
MEDIA_FORBIDDEN_CHARACTERS = ":*?\"<>|"
MEDIA_FORBIDDEN_TRAILING_CHARACTERS = (".", " ")
ERROR_BODY_PREVIEW_BYTES = 200


class BlogApiError(Exception):
    pass


def load_environment_file(directory: str) -> None:
    path = os.path.join(directory, ".env")
    if not os.path.isfile(path):
        return
    with open(path, "r", encoding="utf-8") as file:
        for line in file:
            stripped_line = line.strip()
            if not stripped_line or stripped_line.startswith("#") or "=" not in stripped_line:
                continue
            name, value = stripped_line.split("=", 1)
            name = name.strip()
            value = value.strip().strip('"').strip("'")
            if name and name not in os.environ:
                os.environ[name] = value


def repository_directory() -> str:
    return os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


@dataclass(frozen=True)
class BlogSite:
    site_url: str
    editor_key: str
    media_base_url: str

    def media_public_url(self, name: str) -> str:
        if self.media_base_url.startswith(("http://", "https://")):
            prefix = self.media_base_url
        else:
            prefix = f"{self.site_url}{self.media_base_url}"
        return f"{prefix}/{urllib.parse.quote(name)}"


def parse_site(entry: Any) -> BlogSite:
    if not isinstance(entry, dict):
        raise BlogApiError(f"{SITES_ENVIRONMENT_VARIABLE} entries must be JSON objects")
    site_url = str(entry.get(SITE_URL_KEY, "")).strip().rstrip("/")
    if not site_url:
        raise BlogApiError(f"{SITES_ENVIRONMENT_VARIABLE} entry is missing {SITE_URL_KEY}")
    editor_key = str(entry.get(EDITOR_KEY_KEY, "")).strip()
    if not editor_key:
        raise BlogApiError(
            f"{SITES_ENVIRONMENT_VARIABLE} entry for {site_url} is missing {EDITOR_KEY_KEY}"
        )
    media_base_url = str(entry.get(MEDIA_BASE_URL_KEY, DEFAULT_MEDIA_BASE_URL))
    return BlogSite(site_url, editor_key, media_base_url.strip().rstrip("/") or DEFAULT_MEDIA_BASE_URL)


def configured_sites() -> List[BlogSite]:
    raw_sites = os.environ.get(SITES_ENVIRONMENT_VARIABLE, "").strip()
    if not raw_sites:
        raise BlogApiError(f"{SITES_ENVIRONMENT_VARIABLE} is not set")
    try:
        site_entries = json.loads(raw_sites)
    except json.JSONDecodeError as error:
        raise BlogApiError(f"{SITES_ENVIRONMENT_VARIABLE} is not valid JSON: {error}") from error
    if not isinstance(site_entries, list) or not site_entries:
        raise BlogApiError(f"{SITES_ENVIRONMENT_VARIABLE} must be a non-empty JSON array")
    return [parse_site(entry) for entry in site_entries]


def configured_media_base_url() -> str:
    if not os.environ.get(SITES_ENVIRONMENT_VARIABLE, "").strip():
        return DEFAULT_MEDIA_BASE_URL
    return configured_sites()[0].media_base_url


def validate_media_name(raw_name: str) -> str:
    if not raw_name or raw_name in (".", ".."):
        raise BlogApiError("media name is required and cannot be a dot or dot-dot")
    if "/" in raw_name or "\\" in raw_name:
        raise BlogApiError("media name cannot contain slashes")
    for character in raw_name:
        if ord(character) < 32 or ord(character) == 127:
            raise BlogApiError("media name contains invalid characters")
        if character in MEDIA_FORBIDDEN_CHARACTERS:
            raise BlogApiError("media name contains invalid characters")
    if raw_name.endswith(MEDIA_FORBIDDEN_TRAILING_CHARACTERS):
        raise BlogApiError("media name cannot end with a dot or a space")
    return raw_name


def media_api_path(name: str) -> str:
    return f"/api/media/{urllib.parse.quote(name, safe='')}"


class RustyBloggerClient:
    def __init__(self, site: BlogSite) -> None:
        self.site = site
        self.site_url = site.site_url
        self.editor_key = site.editor_key

    def send(
        self,
        method: str,
        path: str,
        payload: Optional[bytes] = None,
        content_type: Optional[str] = None,
    ) -> Tuple[int, bytes]:
        headers = {"Accept": "application/json"}
        if self.editor_key:
            headers[EDITOR_KEY_HEADER] = self.editor_key
        if content_type:
            headers["Content-Type"] = content_type
        request = urllib.request.Request(
            f"{self.site_url}{path}", data=payload, headers=headers, method=method
        )
        try:
            with urllib.request.urlopen(request, timeout=REQUEST_TIMEOUT_SECONDS) as response:
                return response.status, response.read()
        except urllib.error.HTTPError as error:
            return error.code, error.read()

    def send_json(self, method: str, path: str, payload: Any) -> Tuple[int, bytes]:
        return self.send(method, path, json.dumps(payload).encode("utf-8"), "application/json")

    def parse_json(self, body: bytes) -> Any:
        try:
            return json.loads(body.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as error:
            raise BlogApiError(f"response is not valid JSON: {error}") from error

    def require_status(
        self,
        status: int,
        body: bytes,
        expected_statuses: Tuple[int, ...],
        operation: str,
    ) -> None:
        if status in expected_statuses:
            return
        preview = body[:ERROR_BODY_PREVIEW_BYTES].decode("utf-8", errors="replace").strip()
        message = f"{operation} failed: {status}"
        if preview:
            message = f"{message} {preview}"
        raise BlogApiError(message)

    def get_post(self, slug: str, language: str) -> Optional[Dict[str, Any]]:
        encoded_slug = urllib.parse.quote(slug, safe="")
        query = urllib.parse.urlencode({"lang": language})
        status, body = self.send("GET", f"/api/posts/{encoded_slug}?{query}")
        if status == 404:
            return None
        self.require_status(status, body, (200,), "read post")
        post = self.parse_json(body)
        if post.get("language") != language:
            return None
        return post

    def upsert_post(self, post: Dict[str, Any]) -> None:
        existing_post = self.get_post(post["slug"], post["language"])
        encoded_slug = urllib.parse.quote(post["slug"], safe="")
        if existing_post is None:
            status, body = self.send_json("POST", "/api/posts", post)
            self.require_status(status, body, (200, 201), "create post")
            return
        post["published_unix_seconds"] = existing_post.get("published_unix_seconds")
        post["published_date"] = existing_post.get("published_date")
        status, body = self.send_json("PUT", f"/api/posts/{encoded_slug}", post)
        self.require_status(status, body, (200, 201), "update post")

    def delete_post(self, slug: str, language: str) -> None:
        encoded_slug = urllib.parse.quote(slug, safe="")
        query = urllib.parse.urlencode({"lang": language})
        status, body = self.send("DELETE", f"/api/posts/{encoded_slug}?{query}")
        self.require_status(status, body, (204,), "delete post")

    def list_media(self) -> List[Dict[str, Any]]:
        status, body = self.send("GET", "/api/media")
        self.require_status(status, body, (200,), "list media")
        listing = self.parse_json(body)
        return listing.get("entries", [])

    def media_exists(self, name: str) -> bool:
        status, body = self.send("GET", media_api_path(name))
        if status == 404:
            return False
        self.require_status(status, body, (200,), "read media entry")
        return True

    def read_media(self, name: str) -> bytes:
        status, body = self.send("GET", media_api_path(name))
        self.require_status(status, body, (200,), "read media")
        return body

    def upload_media(
        self,
        name: str,
        content: bytes,
        content_type: Optional[str] = None,
    ) -> Dict[str, Any]:
        status, body = self.send(
            "PUT",
            media_api_path(name),
            content,
            content_type or "application/octet-stream",
        )
        self.require_status(status, body, (200, 201), "upload media")
        return self.parse_json(body)

    def delete_media(self, name: str) -> None:
        status, body = self.send("DELETE", media_api_path(name))
        self.require_status(status, body, (204,), "delete media")
