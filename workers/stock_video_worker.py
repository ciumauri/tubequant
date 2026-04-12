#!/usr/bin/env python3
"""
Stock Video Worker for TubeQuant
Integrates stock video acquisition and processing with the main system
"""

import os
import sys
import json
import logging
import time
from pathlib import Path
from typing import Dict, Any, Optional

# Load environment variables from .env file
env_path = Path(__file__).parent.parent / '.env'
if env_path.exists():
    with open(env_path) as f:
        for line in f:
            line = line.strip()
            if line and not line.startswith('#') and '=' in line:
                key, value = line.split('=', 1)
                os.environ[key] = value.strip()

# Add repository root to path
repo_root = Path(__file__).parent.parent
sys.path.insert(0, str(repo_root))

from workers.worker_utils import run_lock, log_structured
from services.stock_video import SceneGenerator, StockVideoService, VideoAssemblerService

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


class StockVideoWorker:
    """Worker for processing video generation with stock footage integration"""
    
    def __init__(self):
        self.worker_name = "stock_video_worker"
        self.lock_path = "/tmp/stock_video_worker.lock"
        
        # Initialize stock video services
        self.scene_generator = SceneGenerator(
            pexels_key=os.getenv('PEXELS_API_KEY'),
            pixabay_key=os.getenv('PIXABAY_API_KEY'),
            output_dir="assets/scenes",
            temp_dir="/tmp/tubequant_videos",
        )
        self.stock_video_service = StockVideoService(
            pexels_key=os.getenv('PEXELS_API_KEY'),
            pixabay_key=os.getenv('PIXABAY_API_KEY'),
        )
        self.video_assembler_service = VideoAssemblerService(output_dir="generated_videos")
    
    def process_video_generation(self, task_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Process a video generation task with stock video integration
        
        Args:
            task_data: Dictionary containing task parameters
                - user_id: User ID
                - script_path: Path to script JSON
                - audio_path: Path to narration audio
                - output_filename: Desired output filename
                
        Returns:
            Dictionary with processing results
        """
        user_id = task_data.get('user_id')
        script_path = task_data.get('script_path')
        audio_path = task_data.get('audio_path')
        output_filename = task_data.get('output_filename', f'video_{user_id}_{int(time.time())}.mp4')
        
        try:
            log_structured(self.worker_name, "info", "task_started", 
                         user_id=user_id, script_path=script_path)
            
            # 1. Generate scenes from script
            log_structured(self.worker_name, "info", "generating_scenes")
            scenes = self.scene_generator.generate_scenes_from_script(script_path)
            
            # 2. Get statistics
            stats = self.scene_generator.get_statistics(scenes)
            log_structured(self.worker_name, "info", "scene_stats", **stats)
            
            # 3. Process all scenes (download stock videos)
            log_structured(self.worker_name, "info", "processing_scenes")
            processed_scenes = self.scene_generator.process_all_scenes(scenes)

            # Scene-level observability: stock vs AI decision and source details.
            for scene in processed_scenes:
                log_structured(
                    self.worker_name,
                    "info",
                    "scene_decision",
                    scene_number=scene.scene_number,
                    video_source=scene.video_source,
                    stock_provider=scene.stock_provider,
                    stock_video_id=scene.stock_video_id,
                    stock_video_url=scene.stock_video_url,
                    fallback_reason=scene.fallback_reason,
                    has_video_path=bool(scene.video_path)
                )
            
            # 4. Save production guide
            production_guide_path = f"generated_videos/production_guide_{user_id}.json"
            self.scene_generator.save_production_guide(processed_scenes, production_guide_path)
            
            # 5. Assemble final video (if audio provided)
            final_video_path = None
            if audio_path and Path(audio_path).exists():
                log_structured(self.worker_name, "info", "assembling_final_video")
                successful_scenes = [scene for scene in processed_scenes if scene.video_path]
                if not successful_scenes:
                    raise ValueError("No processed scenes available for final assembly")
                final_video_path = self.video_assembler_service.assemble(
                    video_folder=str(self.scene_generator.video_downloader.output_dir),
                    audio_path=audio_path,
                    output_filename=output_filename,
                    crossfade_duration=0.0
                )
                log_structured(
                    self.worker_name,
                    "info",
                    "assembly_completed",
                    scenes_ready=len(successful_scenes),
                    scenes_total=len(processed_scenes),
                    output_path=final_video_path
                )
            else:
                log_structured(self.worker_name, "warning", "no_audio_provided")
            
            # 6. Cleanup temporary files
            self.scene_generator.video_downloader.cleanup_temp_files()
            
            # Prepare result
            result = {
                'success': True,
                'user_id': user_id,
                'final_video_path': final_video_path,
                'production_guide_path': production_guide_path,
                'statistics': stats,
                'processed_scenes': len(processed_scenes)
            }
            
            log_structured(self.worker_name, "info", "task_completed", **result)
            return result
            
        except Exception as e:
            error_msg = str(e)
            log_structured(self.worker_name, "error", "task_failed", 
                         user_id=user_id, error=error_msg)
            
            return {
                'success': False,
                'user_id': user_id,
                'error': error_msg
            }
    
    def test_api_connectivity(self) -> Dict[str, Any]:
        """Test API connectivity for stock video providers"""
        try:
            # Test searches
            test_queries = ["pressure", "pilot", "wisdom"]
            results = {}
            
            for query in test_queries:
                result = self.stock_video_service.search_by_queries([query])
                results[query] = {
                    'found': result is not None,
                    'source': result.get('source') if result else None
                }
            
            vz_acc = (os.getenv("VECTEEZY_ACCOUNT_ID") or "").strip()
            vz_ok = False
            if vz_acc and (os.getenv("VECTEEZY_API_KEY") or "").strip():
                try:
                    int(vz_acc)
                    vz_ok = True
                except ValueError:
                    vz_ok = False
            return {
                'success': True,
                'api_tests': results,
                'pexels_configured': bool(os.getenv('PEXELS_API_KEY')),
                'pixabay_configured': bool(os.getenv('PIXABAY_API_KEY')),
                'vecteezy_configured': vz_ok,
            }
            
        except Exception as e:
            return {
                'success': False,
                'error': str(e)
            }


def main():
    """Main worker entry point"""
    import time
    
    worker = StockVideoWorker()
    
    # Use lock to prevent duplicate executions
    with run_lock(worker.lock_path) as acquired:
        if not acquired:
            log_structured(worker.worker_name, "warning", "already_running")
            return
        
        log_structured(worker.worker_name, "info", "worker_started")
        
        # Parse command line arguments
        if len(sys.argv) < 2:
            print("Usage: python stock_video_worker.py [test|process] [task_file]")
            sys.exit(1)
        
        command = sys.argv[1]
        
        if command == "test":
            # Test API connectivity
            result = worker.test_api_connectivity()
            print(json.dumps(result, indent=2))
            
        elif command == "process":
            if len(sys.argv) < 3:
                print("Usage: python stock_video_worker.py process task_file.json")
                sys.exit(1)
            
            # Process video generation task
            task_file = sys.argv[2]
            
            if not Path(task_file).exists():
                print(f"Task file not found: {task_file}")
                sys.exit(1)
            
            with open(task_file, 'r') as f:
                task_data = json.load(f)
            
            result = worker.process_video_generation(task_data)
            print(json.dumps(result, indent=2))
            
        else:
            print(f"Unknown command: {command}")
            sys.exit(1)
        
        log_structured(worker.worker_name, "info", "worker_completed")


if __name__ == "__main__":
    main()
