"""
Video Assembler - Final video compilation using FFmpeg
Combines all trimmed clips with narration audio into final video
"""

import os
import subprocess
import tempfile
from pathlib import Path
from typing import List, Optional
import logging

logger = logging.getLogger(__name__)


class VideoAssembler:
    """Assembles final video from clips and audio using FFmpeg"""
    
    def __init__(self, output_dir: str = "generated_videos"):
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)
        
        # Check FFmpeg availability
        if not self._check_ffmpeg():
            raise RuntimeError("FFmpeg is not installed or not in PATH")
    
    def assemble_final_video(
        self,
        video_folder: str,
        audio_path: str,
        output_filename: str = "final_video.mp4",
        crossfade_duration: float = 0.5
    ) -> str:
        """
        Assemble final video from clips and narration audio.
        
        Args:
            video_folder: Folder containing scene clips (scene_001.mp4, scene_002.mp4, etc.)
            audio_path: Path to narration audio file
            output_filename: Name of output video file
            crossfade_duration: Duration of crossfade between scenes (0 for hard cuts)
            
        Returns:
            Path to the assembled final video
        """
        video_folder = Path(video_folder)
        audio_path = Path(audio_path)
        output_path = self.output_dir / output_filename
        
        if not video_folder.exists():
            raise FileNotFoundError(f"Video folder not found: {video_folder}")
        
        if not audio_path.exists():
            raise FileNotFoundError(f"Audio file not found: {audio_path}")
        
        # Get sorted list of video clips
        video_clips = sorted(video_folder.glob("scene_*.mp4"))
        
        if not video_clips:
            raise ValueError(f"No video clips found in {video_folder}")
        
        logger.info(f"Found {len(video_clips)} video clips to assemble")
        
        try:
            if crossfade_duration > 0:
                # Use crossfade transitions
                return self._assemble_with_crossfade(video_clips, audio_path, output_path, crossfade_duration)
            else:
                # Use simple concatenation (faster)
                return self._assemble_simple_concat(video_clips, audio_path, output_path)
                
        except Exception as e:
            logger.error(f"Error assembling video: {e}")
            raise
    
    def _assemble_simple_concat(self, video_clips: List[Path], audio_path: Path, output_path: Path) -> str:
        """Simple concatenation using FFmpeg concat demuxer"""
        
        # Create concat list file
        with tempfile.NamedTemporaryFile(mode='w', suffix='.txt', delete=False) as concat_file:
            concat_list_path = concat_file.name
            
            for clip in video_clips:
                # Use absolute paths to avoid issues
                abs_path = clip.resolve()
                concat_file.write(f"file '{abs_path}'\n")
        
        try:
            # FFmpeg command for concatenation
            command = [
                'ffmpeg', '-y',  # Overwrite output file
                '-f', 'concat',  # Use concat demuxer
                '-safe', '0',    # Allow unsafe paths
                '-i', concat_list_path,  # Input concat list
                '-i', str(audio_path),   # Audio input
                '-c:v', 'libx264',       # Video codec
                '-pix_fmt', 'yuv420p',   # Pixel format for compatibility
                '-c:a', 'aac',           # Audio codec
                '-b:a', '192k',          # Audio bitrate
                '-shortest',             # Shortest duration determines output length
                '-movflags', '+faststart', # Optimize for web streaming
                str(output_path)
            ]
            
            logger.info("Starting video assembly with simple concatenation")
            self._run_ffmpeg_command(command)
            
            logger.info(f"Successfully assembled video: {output_path}")
            return str(output_path)
            
        finally:
            # Clean up temporary concat file
            os.unlink(concat_list_path)
    
    def _assemble_with_crossfade(self, video_clips: List[Path], audio_path: Path, output_path: Path, crossfade_duration: float) -> str:
        """Assemble with crossfade transitions between clips"""
        
        if len(video_clips) < 2:
            # If only one clip, use simple concat
            return self._assemble_simple_concat(video_clips, audio_path, output_path)
        
        # Build complex filter graph for crossfades
        filter_complex = []
        inputs = []
        
        # Add all video inputs
        for i, clip in enumerate(video_clips):
            inputs.extend(['-i', str(clip)])
        
        # Get total number of inputs (video clips + audio)
        num_videos = len(video_clips)
        audio_index = num_videos
        
        # Add audio input
        inputs.extend(['-i', str(audio_path)])
        
        # Build crossfade filter chain
        current_output = f"[0:v]"
        
        for i in range(1, num_videos):
            next_input = f"[{i}:v]"
            crossfade_filter = f"xfade=transition=fade:duration={crossfade_duration}:offset={i*crossfade_duration}"
            
            if i == num_videos - 1:
                # Last video, no need for output label
                filter_complex.append(f"{current_output}{next_input}{crossfade_filter}")
            else:
                # Intermediate video, label output for next iteration
                output_label = f"[v{i}]"
                filter_complex.append(f"{current_output}{next_input}{crossfade_filter}{output_label}")
                current_output = output_label
        
        # Join all filter commands
        filter_string = ";".join(filter_complex)
        
        # Final FFmpeg command
        command = [
            'ffmpeg', '-y'
        ] + inputs + [
            '-filter_complex', filter_string,
            '-map', f'[{num_videos-1}:v]' if num_videos > 1 else '[0:v]',  # Map final video output
            '-map', f'[{audio_index}:a]',  # Map audio
            '-c:v', 'libx264',
            '-pix_fmt', 'yuv420p',
            '-c:a', 'aac',
            '-b:a', '192k',
            '-shortest',
            '-movflags', '+faststart',
            str(output_path)
        ]
        
        logger.info(f"Starting video assembly with crossfade transitions ({crossfade_duration}s)")
        self._run_ffmpeg_command(command)
        
        logger.info(f"Successfully assembled video with crossfades: {output_path}")
        return str(output_path)
    
    def add_subtitles(self, video_path: str, subtitles_path: str, output_path: Optional[str] = None) -> str:
        """Add subtitles to an existing video"""
        video_path = Path(video_path)
        subtitles_path = Path(subtitles_path)
        
        if output_path is None:
            output_path = video_path.parent / f"{video_path.stem}_with_subs.mp4"
        
        command = [
            'ffmpeg', '-y',
            '-i', str(video_path),
            '-i', str(subtitles_path),
            '-c', 'copy',
            '-c:s', 'mov_text',
            '-metadata:s:s:0', 'language=por',  # Portuguese subtitles
            '-movflags', '+faststart',
            str(output_path)
        ]
        
        logger.info(f"Adding subtitles to video: {output_path}")
        self._run_ffmpeg_command(command)
        
        return str(output_path)
    
    def create_thumbnail(self, video_path: str, timestamp: float = 1.0, output_path: Optional[str] = None) -> str:
        """Extract a thumbnail from video at specified timestamp"""
        video_path = Path(video_path)
        
        if output_path is None:
            output_path = video_path.parent / f"{video_path.stem}_thumbnail.jpg"
        
        command = [
            'ffmpeg', '-y',
            '-i', str(video_path),
            '-ss', str(timestamp),
            '-vframes', '1',
            '-q:v', '2',  # High quality
            str(output_path)
        ]
        
        logger.info(f"Creating thumbnail: {output_path}")
        self._run_ffmpeg_command(command)
        
        return str(output_path)
    
    def _run_ffmpeg_command(self, command: List[str]) -> None:
        """Execute FFmpeg command with proper error handling"""
        try:
            result = subprocess.run(
                command,
                capture_output=True,
                text=True,
                timeout=3600  # 1 hour timeout
            )
            
            if result.returncode != 0:
                error_msg = f"FFmpeg failed with code {result.returncode}"
                if result.stderr:
                    error_msg += f": {result.stderr}"
                raise RuntimeError(error_msg)
                
        except subprocess.TimeoutExpired:
            raise RuntimeError("FFmpeg command timed out after 1 hour")
        except FileNotFoundError:
            raise RuntimeError("FFmpeg not found. Please install FFmpeg")
    
    def _check_ffmpeg(self) -> bool:
        """Check if FFmpeg is available"""
        try:
            result = subprocess.run(
                ['ffmpeg', '-version'],
                capture_output=True,
                text=True,
                timeout=10
            )
            return result.returncode == 0
        except (subprocess.TimeoutExpired, FileNotFoundError):
            return False
    
    def get_video_info(self, video_path: str) -> dict:
        """Get detailed video information using FFprobe"""
        try:
            command = [
                'ffprobe',
                '-v', 'quiet',
                '-print_format', 'json',
                '-show_format',
                '-show_streams',
                str(video_path)
            ]
            
            result = subprocess.run(command, capture_output=True, text=True, timeout=30)
            
            if result.returncode == 0:
                import json
                probe_data = json.loads(result.stdout)
                
                # Extract relevant information
                video_stream = next((s for s in probe_data['streams'] if s['codec_type'] == 'video'), None)
                audio_stream = next((s for s in probe_data['streams'] if s['codec_type'] == 'audio'), None)
                
                return {
                    'duration': float(probe_data['format']['duration']),
                    'size': int(probe_data['format']['size']),
                    'video_codec': video_stream['codec_name'] if video_stream else None,
                    'audio_codec': audio_stream['codec_name'] if audio_stream else None,
                    'resolution': f"{video_stream['width']}x{video_stream['height']}" if video_stream else None,
                    'fps': eval(video_stream['r_frame_rate']) if video_stream else None
                }
        except Exception as e:
            logger.error(f"Error getting video info: {e}")
            return {}
