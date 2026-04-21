# Sistema Multi-LLM com BYOK (Bring Your Own Key)

> Índice geral da pasta `docs/`: **[README.md](./README.md)**.

## Overview

O TubeQuant agora suporta múltiplos provedores de LLM com sistema BYOK, permitindo que os usuários configurem suas próprias chaves de API para diferentes modelos de IA.

## Provedores Suportados

### 1. OpenAI
- **Modelos**: GPT-4, GPT-4 Turbo, GPT-3.5 Turbo
- **Streaming**: ✅ Suportado
- **Functions**: ✅ Suportado
- **Max Tokens**: 4,096

### 2. Google Gemini
- **Modelos**: Gemini 1.5 Pro, Gemini 1.0 Pro, Gemini Pro Vision
- **Streaming**: ✅ Suportado
- **Functions**: ❌ Não suportado
- **Max Tokens**: 8,192

### 3. Groq
- **Modelos**: Llama3-70B-8192, Llama3-8B-8192, Mixtral-8x7B-32768
- **Streaming**: ✅ Suportado
- **Functions**: ✅ Suportado
- **Max Tokens**: 8,192

### 4. Anthropic Claude
- **Modelos**: Claude-3 Opus, Claude-3 Sonnet, Claude-3 Haiku
- **Streaming**: ✅ Suportado
- **Functions**: ✅ Suportado
- **Max Tokens**: 4,096

## Configuração

### 1. Migração do Banco de Dados

Execute a migração para criar as novas tabelas:

```bash
cd apps/api
alembic upgrade head
```

### 2. Configuração da Chave de Criptografia

No arquivo `.env`, defina a chave de criptografia:

```env
LLM_ENCRYPTION_KEY=sua-chave-secreta-32-bytes
```

### 3. Instalação das Dependências

```bash
# OpenAI (já existente)
pip install openai

# Google Gemini
pip install google-generativeai

# Groq (usa API compatível com OpenAI)
pip install openai  # Já instalado

# Anthropic
pip install anthropic

# Criptografia
pip install cryptography
```

## API Endpoints

### Gerenciamento de Configurações

#### Listar Provedores Disponíveis
```
GET /api/llm/providers
```

#### Criar/Atualizar Configuração
```
POST /api/llm/configs
{
  "provider": "gemini",
  "api_key": "sua-api-key",
  "model": "gemini-1.5-pro",
  "custom_settings": {}
}
```

#### Listar Configurações do Usuário
```
GET /api/llm/configs
```

#### Testar Conexão
```
POST /api/llm/test-connection
{
  "provider": "gemini",
  "api_key": "sua-api-key",
  "model": "gemini-1.5-pro"
}
```

#### Deletar Configuração
```
DELETE /api/llm/configs/{config_id}
```

### Geração de Conteúdo

#### Gerar Script de Vídeo
```
POST /api/starter/generate-script?niche=Tecnologia&subniche=Programação&duration_minutes=10
```

#### Gerar Títulos
```
POST /api/starter/generate-titles?topic=Python&niche=Tecnologia&count=5
```

#### Gerar Ideias de Conteúdo
```
POST /api/starter/generate-ideas?niche=Tecnologia&subniche=Programação&count=10
```

### Estatísticas e Uso

#### Estatísticas de Uso
```
GET /api/starter/llm-usage?days=30
```

#### Configurações do Usuário
```
GET /api/starter/llm-configs
```

## Frontend

### Componente LLM Manager

Localização: `/apps/web/components/dashboard/llm-manager.tsx`

Funcionalidades:
- Listar provedores disponíveis
- Adicionar/configurar chaves de API
- Testar conexão com provedores
- Visualizar estatísticas de uso
- Gerenciar configurações existentes

### Página de Configurações

Acesso: `/dashboard/llm-configs`

## Segurança

### Criptografia de Chaves

- Todas as chaves de API são criptografadas usando Fernet (AES-128)
- Chave de criptografia configurada via variável de ambiente
- Chaves só são descriptografadas em memória durante o uso

### Controle de Acesso

- Apenas usuários autenticados podem configurar LLMs
- Cada usuário só vê suas próprias configurações
- Logs de uso associados ao usuário

## Preços e Custos

### Estimativa de Custos por 1K Tokens

| Provedor | Modelo | Custo (USD) |
|----------|---------|---------------|
| OpenAI | GPT-4 | $0.09 |
| OpenAI | GPT-4 Turbo | $0.03 |
| OpenAI | GPT-3.5 Turbo | $0.002 |
| Gemini | Gemini 1.5 Pro | $0.0035 |
| Gemini | Gemini 1.0 Pro | $0.0005 |
| Groq | Llama3-70B | $0.0006 |
| Groq | Llama3-8B | $0.00005 |
| Anthropic | Claude-3 Opus | $0.075 |
| Anthropic | Claude-3 Sonnet | $0.015 |
| Anthropic | Claude-3 Haiku | $0.00025 |

## Monitoramento e Analytics

### Logs de Uso

Tabela: `llm_usage_logs`

Campos:
- `user_id`: ID do usuário
- `provider_name`: Nome do provedor
- `model_name`: Modelo usado
- `tokens_used`: Total de tokens
- `cost_usd`: Custo em USD
- `request_type`: Tipo de requisição
- `response_time_ms`: Tempo de resposta
- `success`: Sucesso/Falha
- `error_message`: Mensagem de erro (se houver)

### Métricas Disponíveis

- Total de requisições
- Taxa de sucesso
- Tokens consumidos
- Custo total
- Tempo médio de resposta
- Uso por provedor

## Integração com Starter AI

O sistema híbrido de LLMs está integrado ao Starter AI para:

1. **Geração de Scripts**: Scripts detalhados para vídeos baseados em nicho/subnicho
2. **Geração de Títulos**: Títulos otimizados para YouTube SEO
3. **Geração de Ideias**: Ideias de conteúdo com análise de potencial viral

### Exemplo de Uso no StarterService

```python
# Gerar script para vídeo
result = starter_service.generate_video_script(
    user_id="user123",
    niche="Tecnologia",
    subniche="Programação",
    duration_minutes=10,
    style="educational",
    provider="gemini",  # Opcional
    model="gemini-1.5-pro"  # Opcional
)
```

## Configuração Avançada

### Settings Customizados

Os usuários podem definir configurações customizadas por provedor:

```json
{
  "temperature": 0.7,
  "max_tokens": 2000,
  "top_p": 0.9,
  "frequency_penalty": 0.0,
  "presence_penalty": 0.0
}
```

### Rate Limits

Cada provedor tem seus próprios limites configurados:

- OpenAI: 3,500 RPM / 90,000 TPM
- Gemini: 60 RPM / 32,000 TPM
- Groq: 30 RPM / 14,400 TPM
- Anthropic: 5 RPM / 40,000 TPM

## Troubleshooting

### Problemas Comuns

1. **Chave de API Inválida**
   - Verifique se a chave está correta
   - Confirme se a chave tem permissões necessárias

2. **Limite de Taxa Excedido**
   - Aguarde o reset do limite
   - Considere upgrade do plano

3. **Modelo Não Disponível**
   - Verifique se o modelo está disponível no provedor
   - Confirme a grafia do nome do modelo

4. **Erro de Criptografia**
   - Verifique a chave de criptografia no .env
   - Garanta que tenha 32 bytes

### Logs e Debug

Ative logs detalhados:

```python
import logging
logging.basicConfig(level=logging.DEBUG)
```

## Roadmap Futuro

### Próximas Funcionalidades

1. **Streaming em Tempo Real**: Respostas streaming no frontend
2. **Fine-tuning Custom**: Suporte a modelos fine-tuned
3. **Balanceamento de Carga**: Distribuição automática entre provedores
4. **Budget Controls**: Limites de gastos por usuário
5. **Modelos Locais**: Suporte a modelos rodando localmente

### Melhorias Planejadas

1. **Cache Inteligente**: Cache de respostas similares
2. **Fallback Automático**: Troca automática de provedor em caso de falha
3. **Análise de Performance**: Métricas detalhadas por tipo de conteúdo
4. **Integração com Vector DB**: Busca semântica de conteúdo gerado

## Suporte

Para dúvidas ou problemas:

1. Verifique os logs da aplicação
2. Consulte a documentação do provedor específico
3. Abra issue no repositório do projeto

---

**Nota**: Este sistema está em fase beta. Recomendamos testes thorough antes de uso em produção.
