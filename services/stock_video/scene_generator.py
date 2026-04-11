"""
Enhanced Scene Generator with Stock Video Integration
Prioritizes stock footage from Pexels/Pixabay before AI generation
"""

import os
import json
from typing import List, Dict, Any, Optional
from pathlib import Path
import logging

try:
    from .stock_provider import StockVideoProvider
    from .video_downloader import VideoDownloader
    from .video_assembler import VideoAssembler
except ImportError:
    from stock_provider import StockVideoProvider
    from video_downloader import VideoDownloader
    from video_assembler import VideoAssembler

logger = logging.getLogger(__name__)


class Scene:
    """Represents a single scene in the video"""
    
    def __init__(self, scene_number: int, narration: str, duration: float):
        self.scene_number = scene_number
        self.narration = narration
        self.duration = duration
        self.keywords = []
        self.stock_video_url = None
        self.stock_video_id = None
        self.stock_provider = None
        self.ai_prompt = None
        self.fallback_reason = None
        self.video_source = None  # 'stock' or 'ai'
        self.video_path = None
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert scene to dictionary for serialization"""
        return {
            'scene_number': self.scene_number,
            'narration': self.narration,
            'duration': self.duration,
            'keywords': self.keywords,
            'stock_video_url': self.stock_video_url,
            'stock_video_id': self.stock_video_id,
            'stock_provider': self.stock_provider,
            'ai_prompt': self.ai_prompt,
            'fallback_reason': self.fallback_reason,
            'video_source': self.video_source,
            'video_path': self.video_path
        }


class SceneGenerator:
    """Enhanced scene generator with stock video integration"""
    
    def __init__(
        self,
        pexels_key: Optional[str] = None,
        pixabay_key: Optional[str] = None,
        freepik_key: Optional[str] = None,
        output_dir: str = "assets/scenes",
        temp_dir: Optional[str] = None,
    ):
        self.stock_provider = StockVideoProvider(pexels_key, pixabay_key, freepik_key)
        self.video_downloader = VideoDownloader(output_dir, temp_dir)
        self.video_assembler = VideoAssembler()
        
        # AI generation settings (for when stock footage isn't available)
        self.ai_fallback_enabled = True
        self.ai_model = "stable-video-diffusion"  # or "cogvideo"
    
    def generate_scenes_from_script(self, script_path: str) -> List[Scene]:
        """
        Parse script and generate scenes with stock video acquisition
        
        Args:
            script_path: Path to script JSON file with narration and timing
            
        Returns:
            List of Scene objects with video sources determined
        """
        script_path = Path(script_path)
        
        if not script_path.exists():
            raise FileNotFoundError(f"Script file not found: {script_path}")
        
        # Load script
        with open(script_path, 'r', encoding='utf-8') as f:
            script_data = json.load(f)
        
        scenes = []
        
        # Process each segment/scene from the script
        for i, segment in enumerate(script_data.get('segments', []), 1):
            narration = segment.get('text', '')
            duration = segment.get('duration', 5.0)  # Default 5 seconds
            
            scene = Scene(i, narration, duration)
            
            # Extract keywords for stock video search
            scene.keywords = self.stock_provider.extract_keywords_from_text(narration)
            
            # Try to find stock video first
            stock_result = self._find_stock_video(narration=narration, keywords=scene.keywords, target_duration=duration)
            
            if stock_result:
                scene.stock_video_url = stock_result['url']
                scene.stock_video_id = stock_result.get('id')
                scene.stock_provider = stock_result.get('source')
                scene.video_source = 'stock'
                logger.info(f"Scene {i}: Found stock video from {stock_result['source']}")
            else:
                # Fallback to AI generation
                if self.ai_fallback_enabled:
                    scene.ai_prompt = self._generate_ai_prompt(narration, scene.keywords)
                    scene.fallback_reason = "no_suitable_stock_video_found"
                    scene.video_source = 'ai'
                    logger.info(f"Scene {i}: Using AI generation fallback")
                else:
                    logger.warning(f"Scene {i}: No stock video found and AI fallback disabled")
            
            scenes.append(scene)
        
        return scenes
    
    def process_all_scenes(self, scenes: List[Scene]) -> List[Scene]:
        """
        Process all scenes: download stock videos or prepare AI prompts
        
        Args:
            scenes: List of Scene objects
            
        Returns:
            Updated Scene objects with video paths
        """
        processed_scenes = []
        
        for scene in scenes:
            try:
                if scene.video_source == 'stock' and scene.stock_video_url:
                    # Download and trim stock video
                    video_path = self.video_downloader.download_and_trim_video(
                        video_url=scene.stock_video_url,
                        target_duration=scene.duration,
                        scene_number=scene.scene_number
                    )
                    scene.video_path = video_path
                    logger.info(f"Downloaded and processed stock video for scene {scene.scene_number}")
                
                elif scene.video_source == 'ai':
                    # Prepare for AI generation (could trigger AI service here)
                    logger.info(f"Scene {scene.scene_number}: Ready for AI generation with prompt: {scene.ai_prompt}")
                    # AI generation would be implemented here
                    # For now, we'll just mark it as ready
                    scene.video_path = f"ai_generated_scene_{scene.scene_number:03d}.mp4"
                
                processed_scenes.append(scene)
                
            except Exception as e:
                logger.error(f"Error processing scene {scene.scene_number}: {e}")
                # Still add the scene even if processing failed
                processed_scenes.append(scene)
        
        return processed_scenes
    
    def assemble_final_video(
        self, 
        scenes: List[Scene], 
        audio_path: str, 
        output_filename: str = "final_video.mp4"
    ) -> str:
        """
        Assemble final video from processed scenes
        
        Args:
            scenes: List of processed Scene objects
            audio_path: Path to narration audio
            output_filename: Output video filename
            
        Returns:
            Path to final assembled video
        """
        # Verify we have video files for all scenes
        video_folder = Path(self.video_downloader.output_dir)
        missing_videos = []
        
        for scene in scenes:
            if scene.video_source == 'stock':
                expected_path = video_folder / f"scene_{scene.scene_number:03d}.mp4"
                if not expected_path.exists():
                    missing_videos.append(scene.scene_number)
        
        if missing_videos:
            raise FileNotFoundError(f"Missing video files for scenes: {missing_videos}")
        
        # Assemble final video
        return self.video_assembler.assemble_final_video(
            video_folder=str(video_folder),
            audio_path=audio_path,
            output_filename=output_filename
        )
    
    def _find_stock_video(self, narration: str, keywords: List[str], target_duration: float) -> Optional[Dict[str, Any]]:
        """Find stock video using keywords with fallback strategy"""
        if not keywords and not narration:
            return None
        
        query_candidates = []
        query_candidates.extend(keywords[:6])

        if len(keywords) >= 2:
            query_candidates.append(" ".join(keywords[:2]))
        if len(keywords) >= 3:
            query_candidates.append(" ".join(keywords[:3]))

        narration_words = narration.split()
        if narration_words:
            query_candidates.append(" ".join(narration_words[:4]))

        # Keep order while removing duplicates and blanks
        deduped_queries = []
        seen = set()
        for query in query_candidates:
            normalized = (query or "").strip()
            if normalized and normalized not in seen:
                deduped_queries.append(normalized)
                seen.add(normalized)

        return self.stock_provider.search_video_cascade(
            queries=deduped_queries,
            orientation="landscape",
            min_width=1280,
            min_height=720,
            min_duration=max(2.0, min(target_duration, 6.0))
        )
    
    def _generate_ai_prompt(self, narration: str, keywords: List[str]) -> str:
        """Generate detailed AI prompt for video generation"""
        
        # Create a comprehensive prompt for AI video generation
        prompt_parts = [
            f"Cinematic scene: {narration}",
            f"Visual elements: {', '.join(keywords)}",
            "Style: Professional documentary footage, 16:9 aspect ratio, 1920x1080",
            "Lighting: Natural, cinematic lighting",
            "Quality: High detail, realistic, 30fps",
            "Camera: Steady shots, smooth movements"
        ]
        
        return ". ".join(prompt_parts)
    
    def save_production_guide(self, scenes: List[Scene], output_path: str) -> None:
        """Save production guide with all scene information"""
        production_guide = {
            'total_scenes': len(scenes),
            'total_duration': sum(scene.duration for scene in scenes),
            'video_sources': {
                'stock': len([s for s in scenes if s.video_source == 'stock']),
                'ai': len([s for s in scenes if s.video_source == 'ai'])
            },
            'scenes': [scene.to_dict() for scene in scenes]
        }
        
        output_path = Path(output_path)
        output_path.parent.mkdir(parents=True, exist_ok=True)
        
        with open(output_path, 'w', encoding='utf-8') as f:
            json.dump(production_guide, f, indent=2, ensure_ascii=False)
        
        logger.info(f"Production guide saved to: {output_path}")
    
    def get_statistics(self, scenes: List[Scene]) -> Dict[str, Any]:
        """Get statistics about the video production"""
        stock_scenes = [s for s in scenes if s.video_source == 'stock']
        ai_scenes = [s for s in scenes if s.video_source == 'ai']
        
        return {
            'total_scenes': len(scenes),
            'total_duration': sum(scene.duration for scene in scenes),
            'stock_video_scenes': len(stock_scenes),
            'ai_generated_scenes': len(ai_scenes),
            'stock_video_percentage': (len(stock_scenes) / len(scenes)) * 100 if scenes else 0,
            'estimated_processing_time': self._estimate_processing_time(scenes)
        }
    
    def _estimate_processing_time(self, scenes: List[Scene]) -> str:
        """Estimate total processing time for all scenes"""
        stock_time = len([s for s in scenes if s.video_source == 'stock']) * 30  # 30s per stock video
        ai_time = len([s for s in scenes if s.video_source == 'ai']) * 300  # 5min per AI generation
        
        total_seconds = stock_time + ai_time
        minutes = total_seconds // 60
        seconds = total_seconds % 60
        
        return f"{minutes}m {seconds}s"
