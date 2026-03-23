"""
Video Downloader - Downloads and trims stock videos to exact duration
Uses MoviePy for video processing and ensures consistent output format
"""

import os
import requests
import tempfile
import subprocess
from typing import Optional
from pathlib import Path
import logging

try:
    from moviepy.editor import VideoFileClip
except ImportError:
    VideoFileClip = None

logger = logging.getLogger(__name__)


class VideoDownloader:
    """Downloads and processes stock videos to exact duration requirements"""
    
    def __init__(self, output_dir: str = "assets/scenes", temp_dir: Optional[str] = None):
        repo_root = Path(__file__).resolve().parents[2]

        output_path = Path(output_dir)
        self.output_dir = output_path if output_path.is_absolute() else (repo_root / output_path)

        temp_base = Path(temp_dir) if temp_dir else Path(tempfile.gettempdir())
        self.temp_dir = temp_base if temp_base.is_absolute() else (repo_root / temp_base)
        self.temp_dir = self.temp_dir / "tubequant_videos"
        
        # Create directories if they don't exist
        self.output_dir.mkdir(parents=True, exist_ok=True)
        self.temp_dir.mkdir(parents=True, exist_ok=True)
        
        self._ffmpeg_available = self._check_ffmpeg()
        if not self._ffmpeg_available and VideoFileClip is None:
            raise ImportError("MoviePy or FFmpeg is required. Install with: pip install moviepy or apt install ffmpeg")
    
    def download_and_trim_video(
        self, 
        video_url: str, 
        target_duration: float, 
        scene_number: int,
        output_filename: Optional[str] = None
    ) -> str:
        """
        Download a stock video and trim it to the exact target duration.
        
        Args:
            video_url: URL of the stock video
            target_duration: Exact duration in seconds for the final clip
            scene_number: Scene number for filename (e.g., 1, 2, 3)
            output_filename: Optional custom filename
            
        Returns:
            Path to the processed video file
        """
        if output_filename is None:
            output_filename = f"scene_{scene_number:03d}.mp4"
        
        output_path = self.output_dir / output_filename
        temp_file = self.temp_dir / f"temp_{scene_number:03d}.mp4"
        
        try:
            # 1. Download the video
            logger.info(f"Downloading video from {video_url}")
            self._download_video(video_url, temp_file)
            
            # 2. Process the video (trim and resize)
            logger.info(f"Processing video to {target_duration}s duration")
            if self._ffmpeg_available:
                self._process_video_ffmpeg(temp_file, output_path, target_duration)
            else:
                self._process_video_moviepy(temp_file, output_path, target_duration)
            
            # 3. Clean up temp file
            temp_file.unlink(missing_ok=True)
            
            logger.info(f"Successfully processed video: {output_path}")
            return str(output_path)
            
        except Exception as e:
            logger.error(f"Error processing video: {e}")
            # Clean up on error
            temp_file.unlink(missing_ok=True)
            output_path.unlink(missing_ok=True)
            raise
    
    def _download_video(self, url: str, output_path: Path) -> None:
        """Download video from URL with streaming"""
        retries = 3
        for attempt in range(1, retries + 1):
            try:
                response = requests.get(url, stream=True, timeout=30)
                response.raise_for_status()

                total_size = int(response.headers.get('content-length', 0))
                downloaded = 0

                with open(output_path, 'wb') as f:
                    for chunk in response.iter_content(chunk_size=1024 * 1024):  # 1MB chunks
                        if chunk:
                            f.write(chunk)
                            downloaded += len(chunk)

                            # Log progress for large files
                            if total_size > 0:
                                progress = (downloaded / total_size) * 100
                                if downloaded % (10 * 1024 * 1024) == 0:  # Log every 10MB
                                    logger.debug(f"Download progress: {progress:.1f}%")
                return
            except Exception as exc:
                if attempt == retries:
                    raise
                logger.warning(f"Download failed (attempt {attempt}/{retries}): {exc}")
    
    def _process_video_ffmpeg(self, input_path: Path, output_path: Path, target_duration: float) -> None:
        """Process video with FFmpeg (faster for long videos)."""
        command = [
            "ffmpeg", "-y",
            "-stream_loop", "-1",
            "-i", str(input_path),
            "-t", f"{target_duration:.3f}",
            "-vf", "scale=1920:1080:force_original_aspect_ratio=decrease,pad=1920:1080:(ow-iw)/2:(oh-ih)/2:black",
            "-r", "30",
            "-c:v", "libx264",
            "-preset", "veryfast",
            "-crf", "20",
            "-pix_fmt", "yuv420p",
            "-an",
            str(output_path)
        ]
        self._run_subprocess(command, timeout=1800)

    def _process_video_moviepy(self, input_path: Path, output_path: Path, target_duration: float) -> None:
        """Process video: trim to duration and standardize format"""
        with VideoFileClip(str(input_path)) as clip:
            original_duration = clip.duration
            
            # Handle different duration scenarios
            if original_duration < target_duration:
                logger.warning(f"Original video ({original_duration:.2f}s) is shorter than target ({target_duration:.2f}s)")
                # Option 1: Loop the video
                final_clip = self._loop_video(clip, target_duration)
            else:
                # Trim from beginning (or could use random start point)
                final_clip = clip.subclip(0, target_duration)
            
            # Standardize resolution to 1080p (16:9 aspect ratio)
            final_clip = self._standardize_resolution(final_clip)
            
            # Write final video with optimal settings for YouTube
            final_clip.write_videofile(
                str(output_path),
                codec='libx264',
                audio_codec='aac',
                bitrate='4000k',  # Good quality for 1080p
                preset='medium',   # Balance between speed and quality
                fps=30,           # Standard frame rate
                logger=None       # Suppress MoviePy's verbose output
            )
    
    def _loop_video(self, clip: VideoFileClip, target_duration: float) -> VideoFileClip:
        """Loop a video to reach target duration"""
        loops_needed = int(target_duration / clip.duration) + 1
        concatenated_clips = [clip] * loops_needed
        
        from moviepy.editor import concatenate_videoclips
        final_clip = concatenate_videoclips(concatenated_clips)
        
        # Trim to exact duration
        return final_clip.subclip(0, target_duration)
    
    def _standardize_resolution(self, clip: VideoFileClip) -> VideoFileClip:
        """Standardize video to 1080p with 16:9 aspect ratio"""
        target_width = 1920
        target_height = 1080
        
        # Get current dimensions
        current_width, current_height = clip.size
        
        # Calculate scaling to fit within 1920x1080 while maintaining aspect ratio
        scale_factor = min(target_width / current_width, target_height / current_height)
        
        if scale_factor < 1:  # Only resize if larger than target
            new_width = int(current_width * scale_factor)
            new_height = int(current_height * scale_factor)
            clip = clip.resize((new_width, new_height))
        
        # Add black bars to achieve exact 16:9 if needed
        final_clip = clip.margin(
            left=(target_width - clip.w) // 2,
            right=(target_width - clip.w) // 2,
            top=(target_height - clip.h) // 2,
            bottom=(target_height - clip.h) // 2,
            color=(0, 0, 0)
        )
        
        return final_clip
    
    def get_video_info(self, video_path: str) -> dict:
        """Get video metadata information"""
        try:
            with VideoFileClip(video_path) as clip:
                return {
                    'duration': clip.duration,
                    'size': clip.size,
                    'fps': clip.fps,
                    'has_audio': clip.audio is not None
                }
        except Exception as e:
            logger.error(f"Error getting video info: {e}")
            return {}
    
    def cleanup_temp_files(self) -> None:
        """Clean up all temporary files"""
        try:
            for temp_file in self.temp_dir.glob("temp_*.mp4"):
                temp_file.unlink(missing_ok=True)
            logger.info("Cleaned up temporary files")
        except Exception as e:
            logger.error(f"Error cleaning temp files: {e}")

    @staticmethod
    def _run_subprocess(command: list, timeout: int) -> None:
        result = subprocess.run(command, capture_output=True, text=True, timeout=timeout)
        if result.returncode != 0:
            stderr = result.stderr.strip() if result.stderr else "unknown error"
            raise RuntimeError(f"FFmpeg processing failed: {stderr}")

    @staticmethod
    def _check_ffmpeg() -> bool:
        try:
            result = subprocess.run(
                ["ffmpeg", "-version"],
                capture_output=True,
                text=True,
                timeout=5
            )
            return result.returncode == 0
        except Exception:
            return False
