import asyncio
import math

import pytest

from factory.clip.engine.services.clip_editor import TimeMap
from factory.clip.engine.services.layout_analyzer import ClipLayoutPlan
from factory.clip.engine.services.rendering_service import RenderRequest, RenderingService
from factory.clip.engine.services.transcription_service import TranscriptSegment, TranscriptWord


class _StubCaptionGenerator:
    def __init__(self):
        self.last_kwargs = None

    async def generate_captions(self, **kwargs):
        self.last_kwargs = kwargs
        return kwargs["output_path"]


def _make_service() -> tuple[RenderingService, _StubCaptionGenerator]:
    svc = RenderingService.__new__(RenderingService)
    stub = _StubCaptionGenerator()
    svc.caption_generator = stub
    return svc, stub


def _sample_segments() -> list[TranscriptSegment]:
    return [
        TranscriptSegment(
            start_time_ms=0,
            end_time_ms=1000,
            text="hello world",
            words=[
                TranscriptWord(word="hello", start_time_ms=0, end_time_ms=400),
                TranscriptWord(word="world", start_time_ms=500, end_time_ms=900),
            ],
        )
    ]


def test_generate_captions_handles_empty_shots_without_index_error(tmp_path):
    svc, stub = _make_service()
    req = RenderRequest(
        video_path="in.mp4",
        output_path=str(tmp_path / "out.mp4"),
        start_time_ms=0,
        end_time_ms=1000,
        source_width=1920,
        source_height=1080,
        transcript_segments=_sample_segments(),
    )
    out_plan = ClipLayoutPlan(shots=[], source_width=1920, source_height=1080)
    time_map = TimeMap([(0, 1000)], window_ms=1000)

    ass_path = asyncio.run(
        svc._generate_captions(req, 1080, 1920, 0, time_map, out_plan, is_landscape=False)
    )
    assert ass_path is not None
    assert stub.last_kwargs["anchors"] == []


@pytest.mark.parametrize("bad_y", [True, False, math.nan, math.inf, -math.inf, 0.05, 0.95, "0.5"])
def test_generate_captions_rejects_invalid_caption_y(tmp_path, bad_y):
    svc, _ = _make_service()
    req = RenderRequest(
        video_path="in.mp4",
        output_path=str(tmp_path / "out.mp4"),
        start_time_ms=0,
        end_time_ms=1000,
        source_width=1920,
        source_height=1080,
        transcript_segments=_sample_segments(),
        caption_y=bad_y,
    )
    out_plan = ClipLayoutPlan(shots=[], source_width=1920, source_height=1080)
    time_map = TimeMap([(0, 1000)], window_ms=1000)

    with pytest.raises(ValueError, match="Invalid caption position"):
        asyncio.run(
            svc._generate_captions(req, 1080, 1920, 0, time_map, out_plan, is_landscape=False)
        )


def test_generate_captions_applies_valid_caption_y_override(tmp_path):
    svc, stub = _make_service()
    req = RenderRequest(
        video_path="in.mp4",
        output_path=str(tmp_path / "out.mp4"),
        start_time_ms=0,
        end_time_ms=1000,
        source_width=1920,
        source_height=1080,
        transcript_segments=_sample_segments(),
        caption_y=0.75,
    )
    out_plan = ClipLayoutPlan(shots=[], source_width=1920, source_height=1080)
    time_map = TimeMap([(0, 1000)], window_ms=1000)

    asyncio.run(
        svc._generate_captions(req, 1080, 1920, 0, time_map, out_plan, is_landscape=False)
    )
    assert stub.last_kwargs["anchors"] == [(10**9, 5, round(1920 * 0.75))]
