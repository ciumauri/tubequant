# Correções Críticas - TubeQuant Starter AI

## 🚨 Prioridade 1 - Funcionalidade Básica

### 1.1 Seed Data Inicial
```sql
-- Criar nichos básicos para testes
INSERT INTO niches (name, category, description) VALUES
('Gaming', 'Entretenimento', 'Jogos e gameplay'),
('Educação', 'Educação', 'Conteúdo educacional'),
('Vlogs', 'Lifestyle', 'Vídeos diários de vida'),
('Tecnologia', 'Tecnologia', 'Reviews e tutoriais tech'),
('Finanças', 'Finanças', 'Educação financeira e investimentos');
```

### 1.2 Autenticação de Teste
```python
# Criar endpoint temporário para token de teste
@router.post("/debug/token")
def get_debug_token():
    return {"access_token": "debug-token-for-testing"}
```

### 1.3 Worker Content Planner Mínimo
```python
# workers/content_planner/run.py
def generate_basic_plan(niche_id: int, days: int = 7):
    return {
        "daily_tasks": [
            "Pesquisar tópicos populares",
            "Gravar vídeo principal",
            "Editar e publicar",
            "Responder comentários"
        ] * days
    }
```

## 🔧 Prioridade 2 - Completar Implementação

### 2.1 Classificação Simples de Nichos
```python
# keywords dictionary básico
NICHE_KEYWORDS = {
    'Gaming': ['gameplay', 'gaming', 'jogo', 'game'],
    'Educação': ['aula', 'curso', 'aprenda', 'educação'],
    'Tecnologia': ['review', 'tutorial', 'tech', 'celular'],
    # ...
}
```

### 2.2 Feature Flags
```python
# app/core/config.py
class Settings:
    ENABLE_STARTER_AI: bool = True
    ENABLE_LLM_ASSIST: bool = False
    ENABLE_REDIS_CACHE: bool = False
```

### 2.3 Cache Simples
```python
# app/services/cache_service.py
class SimpleCache:
    def __init__(self):
        self._cache = {}
    
    def get(self, key: str):
        return self._cache.get(key)
    
    def set(self, key: str, value, ttl: int = 3600):
        self._cache[key] = value
```

## 📋 Prioridade 3 - Melhorias

### 3.1 Validação de Dados
```python
# Adicionar validações nos schemas
class RecommendationRequest(BaseModel):
    goal: Literal['income', 'growth', 'engagement']
    country: str = Field(min_length=2, max_length=2)
    time_available: Literal['low', 'medium', 'high']
```

### 3.2 Logs Estruturados
```python
# app/core/logging.py
logger.info("recommender_started", extra={
    "worker": "recommender",
    "nichos_processed": len(niches),
    "execution_time": elapsed_time
})
```

### 3.3 Testes Automáticos
```python
# tests/test_starter_service.py
def test_get_niches_with_scores():
    # Testar se API retorna nichos com scores
    pass

def test_recommendations_endpoint():
    # Testar endpoint de recomendações
    pass
```

## 🚀 Implementação Imediata (Passos)

1. **HOJE**: Adicionar seed data e token de debug
2. **AMANHÃ**: Implementar content planner básico
3. **ESTA SEMANA**: Completar classificação e feature flags
4. **PRÓXIMA SEMANA**: Adicionar testes e melhorias

## ✅ Checklist de Validação

- [ ] API responde sem erro 401
- [ ] Endpoint `/api/starter/niches` retorna dados
- [ ] Starter Wizard mostra nichos reais
- [ ] Botão "Começar" redireciona corretamente
- [ ] Worker recommender gera scores
- [ ] Content planner cria planos básicos

## 📊 Métricas de Sucesso

- Tempo para setup funcional: < 2 horas
- Número de cliques para primeiro nicho: < 5
- Taxa de erro do starter wizard: < 5%
- Tempo de resposta da API: < 500ms
