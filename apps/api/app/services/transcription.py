import os
import re
from typing import Optional
from youtube_transcript_api import YouTubeTranscriptApi
import yt_dlp

class TranscriptionEngine:
    """Motor de transcrição agnóstico com fallback para Whisper local"""
    
    def __init__(self, model_size: str = "base"):
        self.model_size = model_size
        self.whisper_model = None
        
    def get_video_id(self, url: str) -> str:
        """Extrai video_id da URL do YouTube"""
        if "v=" in url:
            return url.split("v=")[1].split("&")[0]
        return url.split("/")[-1]
    
    def get_transcript(self, url: str) -> str:
        """
        Obtém transcrição do vídeo.
        Tenta legenda oficial primeiro, fallback para Whisper se necessário.
        """
        video_id = self.get_video_id(url)
        
        # TENTATIVA 1: API de Legendas (rápido/grátis)
        try:
            transcript_list = YouTubeTranscriptApi.get_transcript(
                video_id, 
                languages=['pt', 'pt-BR', 'en']
            )
            full_text = " ".join([t['text'] for t in transcript_list])
            return self._clean_transcript(full_text)
        except Exception as e:
            print(f"Legenda oficial não encontrada: {e}")
            return self._download_and_whisper(url)
    
    def _clean_transcript(self, text: str) -> str:
        """Limpa timestamps e formatação da transcrição"""
        # Remove timestamps e formatações
        text = re.sub(r'\[\d+:\d+:\d+\]', '', text)
        text = re.sub(r'\[.*?\]', '', text)
        text = re.sub(r'\s+', ' ', text)
        return text.strip()
    
    def _download_and_whisper(self, url: str) -> str:
        """Download do áudio + transcrição local com Whisper"""
        video_id = self.get_video_id(url)
        audio_file = f"temp_audio_{video_id}"
        
        # Configuração do yt-dlp para download de áudio
        ydl_opts = {
            'format': 'bestaudio/best',
            'postprocessors': [{
                'key': 'FFmpegExtractAudio',
                'preferredcodec': 'mp3',
                'preferredquality': '192',
            }],
            'outtmpl': audio_file,
            'quiet': True,
            'no_warnings': True
        }

        try:
            # Download do áudio
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                ydl.download([url])
            
            # Carrega modelo Whisper (lazy loading — import adiado para não quebrar o startup da API)
            if not self.whisper_model:
                import whisper as _whisper  # noqa: PLC0415
                print(f"Carregando modelo Whisper {self.model_size}...")
                self.whisper_model = _whisper.load_model(self.model_size)
            
            # Transcrição
            result = self.whisper_model.transcribe(f"{audio_file}.mp3")
            transcript = result['text']
            
            # Cleanup
            self._cleanup_files(audio_file)
            
            return transcript.strip()
            
        except Exception as e:
            self._cleanup_files(audio_file)
            raise Exception(f"Erro na transcrição com Whisper: {e}")
    
    def _cleanup_files(self, base_filename: str):
        """Remove arquivos temporários"""
        for ext in ['.mp3', '.webm', '.m4a']:
            file_path = f"{base_filename}{ext}"
            if os.path.exists(file_path):
                try:
                    os.remove(file_path)
                except:
                    pass
