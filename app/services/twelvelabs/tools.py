"""Agent tools backed by the TwelveLabs video understanding platform."""

import json
import traceback

from langchain.tools import StructuredTool
from structlog import get_logger

from app.schemas import TwelveLabsSearchToolInput

from .service import TwelveLabsService

logger = get_logger(__name__)


class TwelveLabsTools:
    """Agent tools for content-aware video search powered by TwelveLabs (Marengo)."""

    service = TwelveLabsService()

    @classmethod
    async def search_videos(cls, query: str, **kwargs) -> str:
        """Search the visual and audio content of the channel's videos.

        Args:
            query: Natural-language description of the moment to find.
            **kwargs: Additional arguments passed through to the service.

        Returns:
            str: JSON-encoded list of matching clips (``video_id``, ``start``, ``end``,
                ``score``, ``thumbnail_url``).
        """
        try:
            results = await cls.service.search_videos(query, **kwargs)
            return json.dumps(results)
        except Exception as e:
            logger.error("Error in TwelveLabs search tool", error=str(e), traceback=traceback.format_exc())
            return json.dumps([])

    @classmethod
    def tool(cls) -> StructuredTool:
        """Create a structured tool for content-aware video search.

        Returns:
            StructuredTool: A tool that searches the actual video content (visual + audio)
                of the channel's videos via TwelveLabs Marengo.
        """
        return StructuredTool.from_function(
            coroutine=cls.search_videos,
            name="twelvelabs_video_search",
            description="Content-aware video search powered by TwelveLabs (Marengo). Unlike transcript search, "
            "this searches what is actually shown and said in the videos (objects, scenes, actions, on-screen "
            "text, spoken audio). Use this tool when the user asks about visual moments or content that may not "
            "appear in the transcript, e.g. 'find the part where they show the dashboard' or 'when do they "
            "demo the product'. Returns the matching clips with their start/end timestamps and a thumbnail.",
            args_schema=TwelveLabsSearchToolInput,
            handle_tool_error=True,
        )
