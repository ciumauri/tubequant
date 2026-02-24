"""
Estrutura fixa do roadmap "First 21 Days" (Meu Lançamento).
Conforme planejamento: 5 fases — Escolha do Nicho (3d), Channel Setup (4d),
30 ideias de vídeo (1d), Geração de vídeos: 10 dias com 3 vídeos por dia (30 vídeos), Upload (3d).
Ideias e vídeos separados, como o upload.
Cada tarefa tem day_number para ordenação/bloqueio e action_type para a UI.
Status vem do banco (user_launch_progress).
"""
from typing import Any

# Link genérico para templates Canva (identidade visual)
CANVA_TEMPLATES_URL = "https://www.canva.com/templates/"


def _phase(phase_id: str, title: str, days_range: str, tasks: list[dict[str, Any]]) -> dict[str, Any]:
    return {"phase_id": phase_id, "title": title, "days_range": days_range, "tasks": tasks}


# Ordem das tarefas: lista plana para bloqueio (desbloqueia ao completar a anterior)
ROADMAP_TASKS_FLAT: list[dict[str, Any]] = []

# --- FASE 1: ESCOLHA DO NICHO (3 dias) ---
ROADMAP_TASKS_FLAT.extend([
    {
        "task_id": "day_1_niche",
        "day_number": 1,
        "title": "Escolha do Nicho",
        "description": "Confirme seu nicho. Veja o RPM médio e canais de referência do banco. (Dia 1 de 2)",
        "action_type": "confirm",
        "action_label": "Confirmar meu nicho",
    },
    {
        "task_id": "day_2_niche",
        "day_number": 2,
        "title": "Escolha do Nicho",
        "description": "Conclua a validação do nicho. (Dia 2 de 2)",
        "action_type": "checklist",
    },
    {
        "task_id": "day_3_channel_name",
        "day_number": 3,
        "title": "Gerar nome do canal",
        "description": "Defina o nome do canal com base no nicho escolhido.",
        "action_type": "checklist",
    },
])

# --- FASE 2: CONFIGURAÇÃO DO CANAL (4 dias) ---
ROADMAP_TASKS_FLAT.extend([
    {
        "task_id": "day_4_make_channel",
        "day_number": 4,
        "title": "Criar seu canal",
        "description": "Crie a conta e o canal no YouTube.",
        "action_type": "checklist",
    },
    {
        "task_id": "day_5_art_logo",
        "day_number": 5,
        "title": "Arte do canal e logo",
        "description": "Banner e arte do canal. Use templates do Canva para seu nicho.",
        "action_type": "link",
        "action_label": "Abrir templates Canva",
        "action_url": CANVA_TEMPLATES_URL,
    },
    {
        "task_id": "day_6_optimize",
        "day_number": 6,
        "title": "Otimizar canal",
        "description": "Use a Descoberta de Canais para adicionar ao Rastreador canais do seu nicho. A IA usará esses canais para gerar sua estratégia de conteúdo.",
        "action_type": "internal_link",
        "action_label": "Ir para Descoberta",
        "action_route": "/dashboard/channel-discovery",
    },
    {
        "task_id": "day_7_keywords",
        "day_number": 7,
        "title": "Processo de palavras-chave",
        "description": "Adicione palavras-chave do canal e otimize para busca.",
        "action_type": "checklist",
    },
])

# --- FASE 3: INICIAR FASE DE GRAVAÇÃO (1 dia) ---
ROADMAP_TASKS_FLAT.extend([
    {
        "task_id": "day_8_video_ideas",
        "day_number": 8,
        "title": "Iniciar fase de gravação",
        "description": "Crie seu plano. Nos Dias 9-18 você gerará 3 ideias e 3 roteiros por dia (cada dia desbloqueia ao marcar o anterior).",
        "action_type": "generate_plan",
        "action_label": "Iniciar fase de gravação",
    },
])

# --- FASE 4: GERAÇÃO DE VÍDEOS (10 dias — 3 vídeos por dia = 30 vídeos) ---
for d in range(9, 19):
    ROADMAP_TASKS_FLAT.append({
        "task_id": f"day_{d}_video",
        "day_number": d,
        "title": f"Geração de vídeos — Dia {d - 8} de 10 (3 vídeos)",
        "description": "Roteiro do dia (3 vídeos). Grave e produza os 3 vídeos.",
        "action_type": "video_execution",
    })

# --- FASE 5: UPLOAD DE VÍDEOS (3 dias) ---
ROADMAP_TASKS_FLAT.extend([
    {
        "task_id": "day_19_upload_private",
        "day_number": 19,
        "title": "Enviar vídeos como privados",
        "description": "Faça upload dos vídeos como privados para revisão.",
        "action_type": "checklist",
    },
    {
        "task_id": "day_20_optimize_videos",
        "day_number": 20,
        "title": "Otimizar vídeos",
        "description": "Títulos, thumbnails e descrições.",
        "action_type": "checklist",
    },
    {
        "task_id": "day_21_schedule",
        "day_number": 21,
        "title": "Agendar vídeos",
        "description": "Agende a publicação. Recomendação: 3 vídeos por dia (ritmo sustentável).",
        "action_type": "checklist",
    },
])

# Task IDs que precisam estar completas para desbloquear "Gerar plano" (Dia 8)
# Usuário conclui Fase 1 e Fase 2 (dias 1-7)
PHASE_2_COMPLETE_TASK_IDS = {t["task_id"] for t in ROADMAP_TASKS_FLAT if t["day_number"] <= 7}

VALID_TASK_IDS = {t["task_id"] for t in ROADMAP_TASKS_FLAT}


def get_phases_grouped() -> list[dict]:
    """Agrupa tarefas por fase: ideias e geração de vídeos separados (como upload). 10 dias = 3 vídeos/dia."""
    phase_1 = [t for t in ROADMAP_TASKS_FLAT if t["day_number"] <= 3]
    phase_2 = [t for t in ROADMAP_TASKS_FLAT if 4 <= t["day_number"] <= 7]
    phase_3 = [t for t in ROADMAP_TASKS_FLAT if t["day_number"] == 8]   # Iniciar fase de gravação
    phase_4 = [t for t in ROADMAP_TASKS_FLAT if 9 <= t["day_number"] <= 18]  # 10 dias, 3 vídeos/dia
    phase_5 = [t for t in ROADMAP_TASKS_FLAT if t["day_number"] >= 19]
    return [
        _phase("choose_niche", "Escolha do Nicho", "1-3", phase_1),
        _phase("channel_setup", "Configuração do Canal", "4-7", phase_2),
        _phase("video_ideas", "Iniciar fase de gravação", "8", phase_3),
        _phase("generating_videos", "Seus primeiros 30 vídeos (3 por dia em 10 dias)", "9-18", phase_4),
        _phase("upload_videos", "Upload de vídeos", "19-21", phase_5),
    ]


ROADMAP_STRUCTURE = get_phases_grouped()
