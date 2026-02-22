"""
Estrutura fixa do roadmap de 21 dias (Meu Lançamento - Onboarding ativo).
Cada tarefa tem day_number para ordenação/bloqueio e action_type para a UI.
Status vem do banco (user_launch_progress).
"""
from typing import Any

# Checklist de configuração do canal (15 itens - ex-página Ajuda)
CHANNEL_CHECKLIST_ITEMS = [
    "Criar conta Google",
    "Criar canal",
    "Adicionar foto de perfil",
    "Adicionar arte do canal (banner)",
    "Adicionar watermark",
    "Verificar canal com telefone",
    "Fazer verificação adicional",
    "Escrever descrição",
    "Escolher país",
    "Adicionar palavras-chave do canal",
    "Adicionar link de inscrição automática",
    "Escolher padrões de upload (categoria e idioma do vídeo)",
    "Se \"feito para crianças\": configurar declaração",
    "Colocar seção \"uploads mais populares\"",
    "Gerenciar permissões",
]

# Link genérico para templates Canva (identidade visual)
CANVA_TEMPLATES_URL = "https://www.canva.com/templates/"


def _phase(phase_id: str, title: str, days_range: str, tasks: list[dict[str, Any]]) -> dict[str, Any]:
    return {"phase_id": phase_id, "title": title, "days_range": days_range, "tasks": tasks}


# Ordem das tarefas: lista plana para bloqueio (desbloqueia ao completar a anterior)
ROADMAP_TASKS_FLAT: list[dict[str, Any]] = []

# --- FASE 1: FUNDAÇÃO (Dias 1-7) ---
ROADMAP_TASKS_FLAT.extend([
    {
        "task_id": "day_1_niche",
        "day_number": 1,
        "title": "Escolha do Nicho & Validação",
        "description": "Confirme seu nicho. Veja o RPM médio e canais de referência do banco.",
        "action_type": "confirm",
        "action_label": "Confirmar meu nicho",
    },
])
# Dias 2-4: Checklist de configuração (15 itens)
for i, label in enumerate(CHANNEL_CHECKLIST_ITEMS, start=1):
    ROADMAP_TASKS_FLAT.append({
        "task_id": f"day_2_{i}",
        "day_number": 2 if i <= 5 else (3 if i <= 10 else 4),
        "title": label,
        "action_type": "checklist",
    })
# Dias 5-7: Identidade visual
ROADMAP_TASKS_FLAT.extend([
    {
        "task_id": "day_5_7_identity",
        "day_number": 5,
        "title": "Identidade Visual",
        "description": "Banner e arte do canal. Use templates do Canva para seu nicho.",
        "action_type": "link",
        "action_label": "Abrir templates Canva",
        "action_url": CANVA_TEMPLATES_URL,
    },
])

# --- FASE 2: ESTRATÉGIA (Dias 8-11) ---
ROADMAP_TASKS_FLAT.extend([
    {
        "task_id": "day_9_outliers",
        "day_number": 9,
        "title": "Selecione canais de referência",
        "description": "Use a Descoberta de Canais para adicionar ao Rastreador canais do seu nicho. A IA usará esses canais para gerar sua estratégia de conteúdo.",
        "action_type": "internal_link",
        "action_label": "Ir para Descoberta",
        "action_route": "/dashboard/channel-discovery",
    },
    {
        "task_id": "day_11_generate_plan",
        "day_number": 11,
        "title": "Gerar Minha Estratégia de Conteúdo",
        "description": "Com os canais selecionados no Rastreador, gere seu plano de vídeos de 7 dias. O plano aparecerá nos Dias 12-21.",
        "action_type": "generate_plan",
        "action_label": "Gerar meu plano de vídeos",
        "action_route": "/dashboard/starter-wizard",
    },
])

# --- FASE 3: EXECUÇÃO (Dias 12-21) — Conteúdo do Plano de Conteúdo ---
for d in range(12, 22):
    ROADMAP_TASKS_FLAT.append({
        "task_id": f"day_{d}_video",
        "day_number": d,
        "title": f"Vídeo {d - 11} (Dia {d})",
        "description": "Grave e publique o vídeo do dia. Conteúdo vem do plano gerado no Dia 11.",
        "action_type": "video_execution",
    })

# Task IDs que definem "Fase 2 completa" (usuário pode gerar plano só após completar estes)
PHASE_2_COMPLETE_TASK_IDS = {"day_9_outliers", "day_11_generate_plan"}

VALID_TASK_IDS = {t["task_id"] for t in ROADMAP_TASKS_FLAT}


def get_phases_grouped() -> list[dict]:
    """Agrupa tarefas por fase para resposta da API (V2: 1-7, 8-11, 12-21)."""
    phase_1 = [t for t in ROADMAP_TASKS_FLAT if t["day_number"] <= 7]
    phase_2 = [t for t in ROADMAP_TASKS_FLAT if 8 <= t["day_number"] <= 11]
    phase_3 = [t for t in ROADMAP_TASKS_FLAT if t["day_number"] >= 12]
    return [
        _phase("foundation", "Fundação", "1-7", phase_1),
        _phase("strategy", "Estratégia", "8-11", phase_2),
        _phase("execution", "Execução", "12-21", phase_3),
    ]


ROADMAP_STRUCTURE = get_phases_grouped()
