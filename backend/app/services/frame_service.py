"""Frame ingestion and validation service."""

from typing import Awaitable, Callable, Optional

from ..config import get_settings
from ..models.guidance import GuidanceResponse, MascotState
from ..models.session import SessionRecord
from ..utils.image_utils import decode_base64_image, validate_and_load_image
from .guidance_service import guidance_service


class FrameService:
    """Validates raw frame bytes/base64 and delegates to GuidanceService."""

    async def handle_frame_bytes(
        self,
        session: SessionRecord,
        raw_bytes: bytes,
        on_stage: Optional[Callable[[MascotState, str], Awaitable[None]]] = None,
    ) -> GuidanceResponse:
        settings = get_settings()
        pil_img, bgr_img = validate_and_load_image(raw_bytes, max_bytes=settings.max_frame_bytes)
        return await guidance_service.process_screen_frame(session, pil_img, bgr_img, on_stage=on_stage)

    async def handle_frame_base64(
        self,
        session: SessionRecord,
        image_base64: str,
        on_stage: Optional[Callable[[MascotState, str], Awaitable[None]]] = None,
    ) -> GuidanceResponse:
        settings = get_settings()
        raw_bytes = decode_base64_image(image_base64, max_bytes=settings.max_frame_bytes)
        return await self.handle_frame_bytes(session, raw_bytes, on_stage=on_stage)


frame_service = FrameService()
