"""Public channel reads against the official Data API or a local fixture."""

import json
from http.client import HTTPException, HTTPSConnection
from typing import Any
from urllib.parse import urlencode

from ..domain.errors import ProviderFailureKind
from .contracts import ProviderFailure


class PublicPage(list[dict[str, Any]]):
    """List-compatible bounded page retaining only whether more data exists."""

    def __init__(self, items: list[dict[str, Any]], *, partial: bool) -> None:
        super().__init__(items)
        self.partial = partial


class PublicChannelAPI:
    def __init__(self, api_key: str) -> None:
        self._key = api_key

    def __call__(self, resource: str, params: dict[str, str | int]) -> list[dict[str, Any]]:
        conn = HTTPSConnection("www.googleapis.com", timeout=8)
        try:
            conn.request(
                "GET",
                f"/youtube/v3/{resource}?{urlencode(params)}",
                headers={"X-Goog-Api-Key": self._key},
            )
            response = conn.getresponse()
            payload = json.loads(response.read())
            if response.status != 200:
                reasons = {e.get("reason") for e in payload.get("error", {}).get("errors", [])}
                kind = ProviderFailureKind.TRANSIENT_FAILURE
                if reasons & {"quotaExceeded", "dailyLimitExceeded"}:
                    kind = ProviderFailureKind.QUOTA_EXCEEDED
                elif response.status == 429 or reasons & {
                    "rateLimitExceeded",
                    "userRateLimitExceeded",
                }:
                    kind = ProviderFailureKind.RATE_LIMITED
                elif reasons & {"playlistItemsNotAccessible", "playlistNotFound"}:
                    kind = ProviderFailureKind.ENTITY_UNAVAILABLE
                elif response.status in (400, 401, 403):
                    kind = ProviderFailureKind.PERMISSION_DENIED
                elif response.status == 404:
                    kind = ProviderFailureKind.ENTITY_NOT_FOUND
                raise ProviderFailure(kind)
            items = payload["items"]
            if not isinstance(items, list) or any(not isinstance(item, dict) for item in items):
                raise ProviderFailure(ProviderFailureKind.TRANSIENT_FAILURE)
            return PublicPage(items, partial=bool(payload.get("nextPageToken")))
        except (OSError, HTTPException, ValueError, KeyError, TypeError, AttributeError):
            # Transport exceptions and malformed payloads can contain secrets or provider text.
            raise ProviderFailure(ProviderFailureKind.TRANSIENT_FAILURE) from None
        finally:
            conn.close()


def fixture_channel_api(resource: str, params: dict[str, str | int]) -> list[dict[str, Any]]:
    ids = ["UC" + c * 22 for c in "abc"]
    titles = ["Systems Lab", "Systems Workshop", "Garden School"]
    if resource == "channels":
        selected = (
            str(params["id"]).split(",")
            if "id" in params
            else [ids[0]]
            if str(params.get("forHandle")).casefold() == "@systemslab"
            else []
        )
        return [
            {
                "id": cid,
                "snippet": {"title": titles[i]},
                "contentDetails": {"relatedPlaylists": {"uploads": "UU" + cid[2:]}},
            }
            for i, cid in enumerate(ids)
            if cid in selected
        ]
    if resource == "search":
        return [{"id": {"channelId": cid}} for cid in ids[1:][: int(params["maxResults"])]]
    if resource == "playlistItems":
        return [{"contentDetails": {"videoId": str(params["playlistId"])[2:13]}}]
    if resource == "videos":
        letter = str(params["id"])[0]
        return [
            {
                "id": params["id"],
                "snippet": {
                    "channelId": "UC" + letter * 22,
                    "title": "Algorithms" if letter in "ab" else "Gardening",
                    "categoryId": "28" if letter in "ab" else "26",
                },
                "status": {"privacyStatus": "public"},
            }
        ]
    raise ValueError("Unknown channel fixture operation")
