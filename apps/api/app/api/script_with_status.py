#!/usr/bin/env python3
"""
API de Geração de Roteiro com Status em Tempo Real
Versão simples usando LLM direto, sem BYOK complexo
"""

import logging
import uuid
import asyncio
import json
from datetime import datetime
from fastapi import APIRouter, BackgroundTasks, WebSocket, WebSocketDisconnect, HTTPException, Body
from pydantic import BaseModel
from typing import Dict, Optional

# Import direto do LLM e banco de dados
import openai
from app.core.database import SessionLocal
from app.models.llm_config import LLMConfig

router = APIRouter(prefix="/api/script-with-status", tags=["script-status"])

class ScriptGenerationRequest(BaseModel):
    reference_url: str
    niche: str = "entretenimento"
    subniche: str = "comedia"
    topic: str = "video engraçado"
    hook_style: str = "counter-intuitive"
    user_id: str = "default-user"

# Armazenamento em memória para status
active_script_tasks = {}
script_subscribers = {}

@router.post("/generate", response_model=Dict)
async def generate_script_with_status(
    background_tasks: BackgroundTasks,
    request: ScriptGenerationRequest = Body(...)
):
    """
    Gera roteiro com status em tempo real usando LLM direto
    """
    task_id = str(uuid.uuid4())
    
    # Iniciar tarefa em background
    background_tasks.add_task(
        generate_script_background,
        task_id,
        request.reference_url,
        request.niche,
        request.subniche,
        request.topic,
        request.hook_style,
        request.user_id
    )
    
    return {
        "task_id": task_id,
        "status": "started",
        "message": "Geração de roteiro iniciada",
        "websocket_url": f"ws://localhost:8001/api/script-status/ws/{task_id}",
        "status_url": f"/api/script-status/status/{task_id}"
    }

async def generate_script_background(
    task_id: str,
    reference_url: str,
    niche: str,
    subniche: str,
    topic: str,
    hook_style: str,
    user_id: str
):
    """
    Gera roteiro em background usando LLM direto
    """
    try:
        # Buscar configuração LLM do banco de dados
        db = SessionLocal()
        try:
            llm_config = db.query(LLMConfig).filter(LLMConfig.is_active == True).first()
            if not llm_config:
                raise Exception("Nenhuma configuração LLM ativa encontrada")
            
            # Configurar OpenAI com a chave do banco
            openai.api_key = llm_config.api_key
            
        finally:
            db.close()
        
        await update_script_task_status(task_id, "generating", 0.0, "Iniciando geração com IA...")
        
        # Progresso
        for i in range(0, 101, 20):
            await update_script_task_status(task_id, "generating", float(i), f"Gerando roteiro com IA... {i}%")
            await asyncio.sleep(1.0)
        
        # Gerar prompt para o LLM
        prompt = f"""
Crie um roteiro completo para um vídeo do YouTube sobre: {topic}

Nicho: {niche}
Subniche: {subniche}
Estilo de gancho: {hook_style}

Estrutura do roteiro:
1. Introdução com gancho forte
2. Desenvolvimento com 3-4 pontos principais
3. Conclusão com call-to-action

O roteiro deve ser:
- Conversacional e engajador
- Entre 300-500 palavras
- Em português do Brasil
- Com hashtags relevantes no final

URL de referência: {reference_url}
"""
        
        # Chamar API do OpenAI com modelo configurado
        response = openai.ChatCompletion.create(
            model=llm_config.model_name or "gpt-3.5-turbo",
            messages=[
                {"role": "system", "content": "Você é um roteirista profissional de YouTube especializado em conteúdo viral."},
                {"role": "user", "content": prompt}
            ],
            max_tokens=800,
            temperature=0.7
        )
        
        script_content = response.choices[0].message.content.strip()
        word_count = len(script_content.split())
        
        # Resultado final
        final_result = {
            "task_id": task_id,
            "reference_url": reference_url,
            "niche": niche,
            "subniche": subniche, 
            "topic": topic,
            "hook_style": hook_style,
            "script": script_content,
            "word_count": word_count,
            "processing_time": "1:00",
            "completed_at": datetime.now().isoformat()
        }
        
        await update_script_task_status(task_id, "completed", 100.0, "Roteiro gerado com IA!", final_result)
        
    except Exception as e:
        logging.error(f"Erro na geração do roteiro {task_id}: {e}")
        await update_script_task_status(task_id, "error", 0.0, f"Erro: {str(e)}")

async def update_script_task_status(task_id: str, status: str, progress: float = 0.0, message: str = "", data: Dict = None):
    """
    Atualiza status de uma tarefa de roteiro e notifica subscribers
    """
    active_script_tasks[task_id] = {
        "status": status,
        "progress": progress,
        "message": message,
        "updated_at": datetime.now().isoformat(),
        **(data or {})
    }
    
    # Notificar todos os subscribers via WebSocket
    if task_id in script_subscribers:
        for websocket in script_subscribers[task_id]:
            try:
                await websocket.send_text(json.dumps({
                    "type": "status_update",
                    "data": active_script_tasks[task_id],
                    "timestamp": datetime.now().isoformat()
                }))
            except:
                pass  # WebSocket desconectado

@router.get("/status/{task_id}", response_model=Dict)
async def get_script_task_status(task_id: str):
    """
    Retorna status atual de uma tarefa de geração de roteiro
    """
    if task_id not in active_script_tasks:
        raise HTTPException(status_code=404, detail="Tarefa não encontrada")
    
    return {
        "task_id": task_id,
        "status": active_script_tasks[task_id],
        "timestamp": datetime.now().isoformat()
    }

@router.websocket("/ws/{task_id}")
async def websocket_script_status(websocket: WebSocket, task_id: str):
    """
    WebSocket para atualizações em tempo real da geração de roteiro
    """
    await websocket.accept()
    
    # Adicionar subscriber
    if task_id not in script_subscribers:
        script_subscribers[task_id] = []
    script_subscribers[task_id].append(websocket)
    
    try:
        # Enviar status atual imediatamente
        if task_id in active_script_tasks:
            await websocket.send_text(json.dumps({
                "type": "status_update",
                "data": active_script_tasks[task_id],
                "timestamp": datetime.now().isoformat()
            }))
        
        # Manter conexão aberta
        while True:
            await asyncio.sleep(1)
            
    except WebSocketDisconnect:
        # Remover subscriber ao desconectar
        if task_id in script_subscribers:
            script_subscribers[task_id].remove(websocket)
            if not script_subscribers[task_id]:
                del script_subscribers[task_id]
