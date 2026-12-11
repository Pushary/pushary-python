"""Tests for decision media upload and attachment. No network: urlopen is patched."""

import io
import json
import os
import tempfile
import unittest
import urllib.error
from unittest import mock

from pushary import PusharyError, PusharyServer
from pushary._media_upload import MEDIA_UPLOAD_FAILED, MEDIA_UPLOAD_TICKET_INVALID
from pushary.client import DEFAULT_BASE_URL
from pushary.decisions import DecisionsResource


VALID_KEY = "pk_live_abc.sk_live_xyz"
R2_URL = "https://bucket.r2.test/decision-media/site/abc?X-Amz-Signature=sig"
PNG_BYTES = bytes([0x89, 0x50, 0x4E, 0x47, 0x0D, 0x0A, 0x1A, 0x0A, 0, 0, 0, 13, 0x49, 0x48, 0x44, 0x52])
MP4_BYTES = bytes([0, 0, 0, 24]) + b"ftypisom" + bytes([0, 0, 2, 0]) + b"isom"


def _json_response(payload):
    body = json.dumps(payload).encode("utf-8")

    class _Resp:
        def read(self):
            return body

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

    return _Resp()


def _ticket(media_id, content_type, size):
    return {
        "id": media_id,
        "url": R2_URL,
        "headers": {"content-type": content_type, "content-length": str(size), "if-none-match": "*"},
        "kind": "video" if content_type.startswith("video/") else "image",
    }


class Recorder:
    def __init__(self, result):
        self.calls = []
        self.result = result

    def __call__(self, method, path, *, body=None, params=None, timeout_seconds=None, headers=None):
        self.calls.append({"method": method, "path": path, "body": body})
        return self.result

    def last_body(self):
        return self.calls[-1]["body"]


class UploadMediaTests(unittest.TestCase):
    def _upload_capturing(self, content, content_type, label):
        calls = []

        def fake_urlopen(request, timeout=None):
            calls.append(request)
            if request.full_url == R2_URL:
                return _json_response({})
            return _json_response(_ticket("media-1", content_type, len(MP4_BYTES)))

        client = PusharyServer(api_key=VALID_KEY)
        with mock.patch("urllib.request.urlopen", fake_urlopen):
            reference = client.decisions.upload_media(content, content_type=content_type, label=label)
        return reference, calls

    def test_reserves_with_type_and_size_then_puts_the_exact_bytes(self):
        reference, calls = self._upload_capturing(MP4_BYTES, "video/mp4", "15 second cut")

        self.assertEqual(reference, {"id": "media-1", "label": "15 second cut"})
        reserve, put = calls
        self.assertEqual(reserve.full_url, f"{DEFAULT_BASE_URL}/decisions/media")
        self.assertEqual(reserve.get_method(), "POST")
        self.assertEqual(json.loads(reserve.data), {"contentType": "video/mp4", "bytes": len(MP4_BYTES)})
        self.assertEqual(put.full_url, R2_URL)
        self.assertEqual(put.get_method(), "PUT")
        self.assertEqual(put.data, MP4_BYTES)

    def test_forwards_signed_headers_without_content_length_or_the_pushary_key(self):
        _, calls = self._upload_capturing(MP4_BYTES, "video/mp4", "15 second cut")

        put_headers = {name.lower(): value for name, value in calls[1].header_items()}
        self.assertEqual(put_headers, {"content-type": "video/mp4", "if-none-match": "*"})

    def test_reads_a_file_path(self):
        with tempfile.NamedTemporaryFile(suffix=".png", delete=False) as handle:
            handle.write(PNG_BYTES)
        try:
            _, calls = self._upload_capturing(handle.name, "image/png", "Feed creative")
        finally:
            os.unlink(handle.name)

        self.assertEqual(json.loads(calls[0].data), {"contentType": "image/png", "bytes": len(PNG_BYTES)})
        self.assertEqual(calls[1].data, PNG_BYTES)

    def test_a_budget_refusal_raises_with_the_server_code_and_never_uploads(self):
        error = urllib.error.HTTPError(
            f"{DEFAULT_BASE_URL}/decisions/media", 429, "Too Many Requests", {},
            io.BytesIO(b'{"error":"Daily media upload budget exhausted until 00:00 UTC","code":"media_budget_exhausted"}'),
        )
        client = PusharyServer(api_key=VALID_KEY)
        with mock.patch("urllib.request.urlopen", side_effect=error) as urlopen:
            with self.assertRaises(PusharyError) as ctx:
                client.decisions.upload_media(PNG_BYTES, content_type="image/png", label="Feed creative")

        self.assertEqual(ctx.exception.status, 429)
        self.assertEqual(ctx.exception.body["code"], "media_budget_exhausted")
        self.assertEqual(urlopen.call_count, 1)

    def test_a_refused_put_raises_with_the_upload_failure_code(self):
        def fake_urlopen(request, timeout=None):
            if request.full_url == R2_URL:
                raise urllib.error.HTTPError(R2_URL, 412, "Precondition Failed", {}, io.BytesIO(b"<Error/>"))
            return _json_response(_ticket("media-2", "image/png", len(PNG_BYTES)))

        client = PusharyServer(api_key=VALID_KEY)
        with mock.patch("urllib.request.urlopen", fake_urlopen):
            with self.assertRaises(PusharyError) as ctx:
                client.decisions.upload_media(PNG_BYTES, content_type="image/png", label="Feed creative")

        self.assertEqual(ctx.exception.status, 412)
        self.assertEqual(ctx.exception.body["code"], MEDIA_UPLOAD_FAILED)

    def test_a_reservation_without_an_upload_url_is_refused(self):
        recorder = Recorder({"id": "media-3", "headers": {}})
        with self.assertRaises(PusharyError) as ctx:
            DecisionsResource(recorder).upload_media(PNG_BYTES, content_type="image/png", label="Feed creative")

        self.assertEqual(ctx.exception.body["code"], MEDIA_UPLOAD_TICKET_INVALID)


class AttachMediaTests(unittest.TestCase):
    def test_create_and_ask_send_images_and_video(self):
        recorder = Recorder({"decisionId": "d1", "status": "pending", "answered": False})
        images = [{"id": "media-1", "label": "Feed creative"}]
        video = {"id": "media-2", "label": "15 second cut"}
        decisions = DecisionsResource(recorder)

        decisions.create("Publish this ad?", external_id="user-1", images=images, video=video)
        decisions.ask("Publish this ad?", external_id="user-1", images=images, video=video, timeout_seconds=0)

        for call in recorder.calls:
            self.assertEqual(call["body"]["images"], images)
            self.assertEqual(call["body"]["video"], video)

    def test_create_without_media_sends_neither_field(self):
        recorder = Recorder({"decisionId": "d1", "status": "pending"})
        DecisionsResource(recorder).create("Publish this ad?")

        self.assertNotIn("images", recorder.last_body())
        self.assertNotIn("video", recorder.last_body())


if __name__ == "__main__":
    unittest.main()
