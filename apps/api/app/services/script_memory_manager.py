#!/usr/bin/env python3
"""
Script Memory Manager - Sistema de memória JSON para controle de progresso
Gerencia estado de geração de roteiros com persistência e retries
"""

import json
import os
from datetime import datetime
from typing import Dict, Any, List, Optional
from pathlib import Path

logger = logging.getLogger(__name__)


class ScriptMemoryManager:
    """
    Gerenciador de memória para controle de progresso de geração de roteiros
    Implementa persistência JSON para retries e continuação
    """
    
    def __init__(self, memory_dir: str = "memory"):
        self.memory_dir = Path(memory_dir)
        self.memory_dir.mkdir(exist_ok=True)
    
    def create_script_session(self, topic: str, initial_data: Dict[str, Any]) -> str:
        """
        Cria nova sessão de geração de roteiro
        
        Args:
            topic: Tópico do roteiro
            initial_data: Dados iniciais (outlier, titles, hook)
            
        Returns:
            session_id: ID único da sessão
        """
        import uuid
        session_id = str(uuid.uuid4())
        
        session_data = {
            "session_id": session_id,
            "topic": topic,
            "status": "created",
            "created_at": datetime.utcnow().isoformat(),
            "updated_at": datetime.utcnow().isoformat(),
            "initial_data": initial_data,
            "script_data": {},
            "progress": {
                "current_step": "outlier_generation",
                "completed_steps": [],
                "total_steps": 6,
                "progress_percentage": 0
            },
            "metadata": {
                "retry_count": 0,
                "errors": [],
                "current_word_count": 0
            }
        }
        
        self._save_session(session_id, session_data)
        logger.info(f"Sessão criada: {session_id} para tópico: {topic}")
        return session_id
    
    def get_session(self, session_id: str) -> Optional[Dict[str, Any]]:
        """
        Obtém dados da sessão
        
        Args:
            session_id: ID da sessão
            
        Returns:
            session_data ou None se não encontrada
        """
        session_file = self.memory_dir / f"{session_id}.json"
        
        if not session_file.exists():
            logger.warning(f"Sessão não encontrada: {session_id}")
            return None
        
        try:
            with open(session_file, 'r', encoding='utf-8') as f:
                return json.load(f)
        except Exception as e:
            logger.error(f"Erro ao ler sessão {session_id}: {e}")
            return None
    
    def update_step_progress(self, session_id: str, step: str, data: Dict[str, Any]) -> bool:
        """
        Atualiza progresso de uma etapa
        
        Args:
            session_id: ID da sessão
            step: Nome da etapa
            data: Dados da etapa
            
        Returns:
            True se sucesso, False se sessão não encontrada
        """
        session = self.get_session(session_id)
        if not session:
            return False
        
        # Atualiza dados específicos da etapa
        if step == "outlier_generation":
            session["script_data"]["outlier"] = data.get("outlier")
        elif step == "title_generation":
            session["script_data"]["titles"] = data.get("titles", [])
            session["script_data"]["selected_title"] = data.get("selected_title")
        elif step == "hook_generation":
            session["script_data"]["hook"] = data.get("hook")
        elif step == "outline_generation":
            session["script_data"]["outline"] = data.get("outline", [])
        elif step == "section_generation":
            section_name = data.get("section_name")
            if section_name:
                session["script_data"]["sections"] = session["script_data"].get("sections", {})
                session["script_data"]["sections"][section_name] = data.get("content")
                
                # Atualiza ideias usadas
                used_ideas = session["metadata"].get("used_ideas", [])
                new_ideas = data.get("key_ideas", [])
                used_ideas.extend(new_ideas)
                session["metadata"]["used_ideas"] = list(set(used_ideas))  # Remove duplicados
                
                # Atualiza contagem de palavras
                session["metadata"]["current_word_count"] += len(data.get("content", "").split())
        elif step == "validation":
            session["metadata"]["validation_results"] = data.get("validation_results")
        elif step == "final_assembly":
            session["script_data"]["final_script"] = data.get("final_script")
            session["status"] = "completed"
        
        # Atualiza progresso
        if step not in session["progress"]["completed_steps"]:
            session["progress"]["completed_steps"].append(step)
        
        # Calcula porcentagem
        completed = len(session["progress"]["completed_steps"])
        total = session["progress"]["total_steps"]
        session["progress"]["progress_percentage"] = int((completed / total) * 100)
        
        # Atualiza timestamp
        session["updated_at"] = datetime.utcnow().isoformat()
        
        self._save_session(session_id, session)
        logger.info(f"Progresso atualizado: {session_id} - {step} ({session['progress']['progress_percentage']}%)")
        return True
    
    def resume_session(self, session_id: str) -> Optional[Dict[str, Any]]:
        """
        Retoma sessão existente
        
        Args:
            session_id: ID da sessão
            
        Returns:
            session_data atualizada ou None
        """
        session = self.get_session(session_id)
        if not session:
            return None
        
        if session["status"] == "completed":
            logger.info(f"Sessão já concluída: {session_id}")
            return session
        
        # Incrementa contador de retries
        session["metadata"]["retry_count"] += 1
        session["status"] = "resumed"
        session["updated_at"] = datetime.utcnow().isoformat()
        
        self._save_session(session_id, session)
        logger.info(f"Sessão retomada: {session_id} (retry #{session['metadata']['retry_count']})")
        return session
    
    def get_next_step(self, session_id: str) -> Optional[str]:
        """
        Obtém próxima etapa a ser executada
        
        Args:
            session_id: ID da sessão
            
        Returns:
            Nome da próxima etapa ou None se concluída
        """
        session = self.get_session(session_id)
        if not session:
            return None
        
        if session["status"] == "completed":
            return None
        
        # Ordem das etapas
        steps_order = [
            "outlier_generation",
            "title_generation", 
            "hook_generation",
            "outline_generation",
            "section_generation",
            "validation",
            "final_assembly"
        ]
        
        completed = set(session["progress"]["completed_steps"])
        
        for step in steps_order:
            if step not in completed:
                return step
        
        return None
    
    def add_error(self, session_id: str, error: str, step: Optional[str] = None) -> bool:
        """
        Adiciona erro à sessão
        
        Args:
            session_id: ID da sessão
            error: Mensagem de erro
            step: Etapa onde ocorreu erro
            
        Returns:
            True se sucesso, False se sessão não encontrada
        """
        session = self.get_session(session_id)
        if not session:
            return False
        
        error_data = {
            "error": error,
            "step": step,
            "timestamp": datetime.utcnow().isoformat(),
            "retry_count": session["metadata"]["retry_count"]
        }
        
        session["metadata"]["errors"].append(error_data)
        
        # Marca como falha se tiver muitos erros
        if len(session["metadata"]["errors"]) >= 5:
            session["status"] = "failed"
        
        session["updated_at"] = datetime.utcnow().isoformat()
        
        self._save_session(session_id, session)
        logger.error(f"Erro adicionado à sessão {session_id}: {error}")
        return True
    
    def list_active_sessions(self) -> List[Dict[str, Any]]:
        """
        Lista sessões ativas (não concluídas nem falhadas)
        
        Returns:
            Lista de sessões ativas
        """
        active_sessions = []
        
        for session_file in self.memory_dir.glob("*.json"):
            try:
                with open(session_file, 'r', encoding='utf-8') as f:
                    session = json.load(f)
                    
                if session["status"] not in ["completed", "failed"]:
                    # Simplifica para retorno
                    simplified = {
                        "session_id": session["session_id"],
                        "topic": session["topic"],
                        "status": session["status"],
                        "progress": session["progress"]["progress_percentage"],
                        "current_step": session["progress"]["current_step"],
                        "created_at": session["created_at"],
                        "retry_count": session["metadata"]["retry_count"]
                    }
                    active_sessions.append(simplified)
            except Exception as e:
                logger.error(f"Erro ao ler sessão {session_file}: {e}")
        
        return active_sessions
    
    def cleanup_old_sessions(self, days: int = 7) -> int:
        """
        Remove sessões antigas
        
        Args:
            days: Dias para considerar uma sessão como antiga
            
        Returns:
            Número de sessões removidas
        """
        from datetime import timedelta
        
        cutoff_time = datetime.utcnow() - timedelta(days=days)
        removed_count = 0
        
        for session_file in self.memory_dir.glob("*.json"):
            try:
                with open(session_file, 'r', encoding='utf-8') as f:
                    session = json.load(f)
                
                # Converte timestamp
                session_time = datetime.fromisoformat(session["updated_at"].replace('Z', '+00:00'))
                
                if session_time < cutoff_time and session["status"] in ["completed", "failed"]:
                    session_file.unlink()
                    removed_count += 1
                    logger.info(f"Sessão antiga removida: {session['session_id']}")
            except Exception as e:
                logger.error(f"Erro ao limpar sessão {session_file}: {e}")
        
        return removed_count
    
    def get_session_statistics(self) -> Dict[str, Any]:
        """
        Obtém estatísticas das sessões
        
        Returns:
            Dicionário com estatísticas
        """
        stats = {
            "total_sessions": 0,
            "completed_sessions": 0,
            "failed_sessions": 0,
            "active_sessions": 0,
            "success_rate": 0.0
        }
        
        for session_file in self.memory_dir.glob("*.json"):
            try:
                with open(session_file, 'r', encoding='utf-8') as f:
                    session = json.load(f)
                
                stats["total_sessions"] += 1
                
                if session["status"] == "completed":
                    stats["completed_sessions"] += 1
                elif session["status"] == "failed":
                    stats["failed_sessions"] += 1
                else:
                    stats["active_sessions"] += 1
            except Exception as e:
                logger.error(f"Erro ao ler sessão {session_file}: {e}")
        
        if stats["total_sessions"] > 0:
            stats["success_rate"] = stats["completed_sessions"] / stats["total_sessions"]
        
        return stats
    
    def _save_session(self, session_id: str, session_data: Dict[str, Any]):
        """Salva dados da sessão em arquivo JSON"""
        session_file = self.memory_dir / f"{session_id}.json"
        
        try:
            with open(session_file, 'w', encoding='utf-8') as f:
                json.dump(session_data, f, indent=2, ensure_ascii=False)
        except Exception as e:
            logger.error(f"Erro ao salvar sessão {session_id}: {e}")
            raise
