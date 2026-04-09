"""
VideoAssemblerService facade for final render orchestration.
"""

from typing import Optional

from .video_assembler import VideoAssembler


class VideoAssemblerService:
    """Simple service wrapper around VideoAssembler."""

    def __init__(self, output_dir: str = "generated_videos"):
        self.assembler = VideoAssembler(output_dir=output_dir)

    def assemble(
        self,
        video_folder: str,
        audio_path: str,
        output_filename: str = "final_video.mp4",
        crossfade_duration: float = 0.0
    ) -> str:
        return self.assembler.assemble_final_video(
            video_folder=video_folder,
            audio_path=audio_path,
            output_filename=output_filename,
            crossfade_duration=crossfade_duration
        )

    def add_subtitles(self, video_path: str, subtitles_path: str, output_path: Optional[str] = None) -> str:
        return self.assembler.add_subtitles(video_path, subtitles_path, output_path)
