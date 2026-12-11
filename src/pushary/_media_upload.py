"""Reserve a media upload with Pushary, then PUT the bytes to the signed URL."""

from __future__ import annotations

import os
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any, Callable, Dict, Mapping, Union

from ._types import DecisionMediaReference
from .errors import PusharyError

MEDIA_UPLOAD_FAILED = "media_upload_failed"
MEDIA_UPLOAD_TICKET_INVALID = "media_upload_ticket_invalid"
_UPLOAD_TIMEOUT_SECONDS = 65.0

MediaContent = Union[bytes, bytearray, str, "os.PathLike[str]"]
RequestFn = Callable[..., Dict[str, Any]]


def _bytes_of(content: MediaContent) -> bytes:
    if isinstance(content, (bytes, bytearray)):
        return bytes(content)
    return Path(content).read_bytes()


def _is_upload_ticket(ticket: Mapping[str, Any]) -> bool:
    headers = ticket.get("headers")
    return (
        isinstance(ticket.get("id"), str)
        and isinstance(ticket.get("url"), str)
        and isinstance(headers, dict)
        and all(isinstance(value, str) for value in headers.values())
    )


def _is_content_length_header(name: str) -> bool:
    return name.lower() == "content-length"


def _headers_for_put(headers: Mapping[str, str]) -> Dict[str, str]:
    return {name: value for name, value in headers.items() if not _is_content_length_header(name)}


def _put_bytes(url: str, payload: bytes, headers: Dict[str, str]) -> None:
    put = urllib.request.Request(url, data=payload, method="PUT", headers=headers)
    try:
        with urllib.request.urlopen(put, timeout=_UPLOAD_TIMEOUT_SECONDS) as response:
            response.read()
    except urllib.error.HTTPError as exc:
        raise PusharyError(
            f"Media upload failed with HTTP {exc.code}",
            status=exc.code,
            body={"code": MEDIA_UPLOAD_FAILED},
        ) from None
    except urllib.error.URLError as exc:
        raise PusharyError(
            f"Media upload failed: {exc.reason}",
            body={"code": MEDIA_UPLOAD_FAILED},
        ) from exc
    except OSError as exc:
        raise PusharyError(
            f"Media upload failed: {exc}",
            body={"code": MEDIA_UPLOAD_FAILED},
        ) from exc


def upload_labeled_media(
    request: RequestFn,
    reservation_path: str,
    content: MediaContent,
    content_type: str,
    label: str,
) -> DecisionMediaReference:
    payload = _bytes_of(content)
    ticket = request("POST", reservation_path, body={"contentType": content_type, "bytes": len(payload)})
    if not _is_upload_ticket(ticket):
        raise PusharyError(
            "Pushary returned an upload reservation without id, url and headers",
            status=200,
            body={"code": MEDIA_UPLOAD_TICKET_INVALID},
        )
    _put_bytes(ticket["url"], payload, _headers_for_put(ticket["headers"]))
    return {"id": ticket["id"], "label": label}
