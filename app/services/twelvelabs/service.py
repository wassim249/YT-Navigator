"""TwelveLabs service for native video search and analysis.

This module wraps the official ``twelvelabs`` SDK to search and analyse the actual
video content of a channel (visual + audio), complementing the transcript-based
semantic and keyword search already provided by ``VectorDatabaseService``.

Two TwelveLabs models are used:

- **Marengo** powers ``search_videos``: semantic search over the visual and audio
  content of the videos stored in a TwelveLabs index.
- **Pegasus** powers ``analyze_video``: open-ended question answering and
  summarisation grounded in a single video.

The whole service is opt-in: it is only usable when ``TWELVELABS_API_KEY`` is set.
When the key is absent the existing transcript-only pipeline is unaffected.
"""

import traceback
from functools import lru_cache
from typing import (
    List,
    Optional,
)

import structlog
from asgiref.sync import sync_to_async
from django.conf import settings

logger = structlog.get_logger(__name__)


class TwelveLabsNotConfiguredError(RuntimeError):
    """Raised when the TwelveLabs service is used without an API key configured."""


class TwelveLabsService:
    """Service for native video search and analysis powered by TwelveLabs.

    Uses the Marengo model for content-aware (visual + audio) video search and the
    Pegasus model for grounded video analysis. The SDK client is created lazily so
    that importing this module never fails when the integration is not configured.
    """

    @staticmethod
    def is_enabled() -> bool:
        """Return whether the TwelveLabs integration is configured.

        Returns:
            bool: ``True`` if ``TWELVELABS_API_KEY`` is set, otherwise ``False``.
        """
        return bool(getattr(settings, "TWELVELABS_API_KEY", None))

    @property
    @lru_cache(maxsize=1)  # noqa: B019
    def client(self):
        """Get a lazily-initialised TwelveLabs SDK client.

        Returns:
            TwelveLabs: An authenticated TwelveLabs client.

        Raises:
            TwelveLabsNotConfiguredError: If ``TWELVELABS_API_KEY`` is not set.
        """
        if not self.is_enabled():
            raise TwelveLabsNotConfiguredError(
                "TWELVELABS_API_KEY is not set. Set it in your environment to enable the TwelveLabs integration."
            )

        # Imported lazily so the SDK is only required when the integration is enabled.
        from twelvelabs import TwelveLabs

        return TwelveLabs(api_key=settings.TWELVELABS_API_KEY)

    async def search_videos(self, query: str, index_id: Optional[str] = None, **kwargs) -> List[dict]:
        """Search the visual and audio content of indexed videos using Marengo.

        Unlike transcript-based search, this matches what is actually shown and said
        in the videos (objects, scenes, actions, spoken audio), which surfaces moments
        that have no transcript or that the transcript fails to capture.

        Args:
            query: Natural-language description of the moment to find.
            index_id: TwelveLabs index to search. Defaults to ``settings.TWELVELABS_INDEX_ID``.
            **kwargs: Additional keyword arguments (unused, kept for tool compatibility).

        Returns:
            List[dict]: Matching clips, each containing ``video_id``, ``start``, ``end``,
                ``score`` and ``thumbnail_url``. Empty list on failure.
        """
        index_id = index_id or getattr(settings, "TWELVELABS_INDEX_ID", None)
        if not index_id:
            logger.warning("No TwelveLabs index configured for search")
            return []

        def _search() -> List[dict]:
            pager = self.client.search.query(
                index_id=index_id,
                query_text=query,
                search_options=settings.TWELVELABS_SEARCH_OPTIONS,
            )
            results = []
            for item in pager:
                results.append(
                    {
                        "video_id": item.video_id,
                        "start": item.start,
                        "end": item.end,
                        "score": getattr(item, "score", None),
                        "thumbnail_url": item.thumbnail_url,
                    }
                )
            return results

        try:
            logger.info("Searching TwelveLabs index", query=query, index_id=index_id)
            results = await sync_to_async(_search, thread_sensitive=False)()
            logger.info("TwelveLabs search returned results", count=len(results))
            return results
        except Exception as e:
            logger.error("Error in TwelveLabs search", error=str(e), traceback=traceback.format_exc())
            return []

    async def analyze_video(self, video_id: str, prompt: str, **kwargs) -> Optional[str]:
        """Answer a question about a single indexed video using Pegasus.

        Args:
            video_id: ID of the video in the TwelveLabs index.
            prompt: Instruction or question to answer about the video.
            **kwargs: Additional keyword arguments (unused, kept for tool compatibility).

        Returns:
            Optional[str]: The generated answer, or ``None`` on failure.
        """

        def _analyze() -> Optional[str]:
            response = self.client.analyze(
                model_name=settings.TWELVELABS_PEGASUS_MODEL,
                video_id=video_id,
                prompt=prompt,
                max_tokens=settings.TWELVELABS_MAX_TOKENS,
            )
            return response.data

        try:
            logger.info("Analysing video with Pegasus", video_id=video_id)
            return await sync_to_async(_analyze, thread_sensitive=False)()
        except Exception as e:
            logger.error("Error in TwelveLabs analysis", error=str(e), traceback=traceback.format_exc())
            return None
