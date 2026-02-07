# DOCUMENTAÇÃO TÉCNICA: TUBEHUNT CLONE (VPH & OUTLIERS)

## 1. OBJETIVO
SaaS para monitoramento estratégico de YouTube. O sistema deve rastrear canais, calcular o VPH (Views Per Hour) em tempo real e identificar vídeos "outliers" (que performam acima da média do canal).

## 2. ESTRUTURA DO MONOREPO (tubehunt-clone)

```
tubequant/
├── apps/
│   ├── web/          # Next.js + Tailwind — Dashboard do usuário
│   └── api/          # FastAPI — Endpoints de consulta e auth
├── packages/
│   ├── shared-types  # TypeScript interfaces (User, Channel, Video, etc.)
│   └── database      # Documentação; modelos SQLAlchemy ficam em apps/api
├── workers/
│   ├── scrapers      # Coleta de vídeos via YouTube Data API
│   └── analyzer      # Cálculo de VPH e detecção de outliers
└── docker-compose.yml
```

## 4. STACK TECNOLÓGICA
- **API:** FastAPI (Python 3.11+)
- **Web:** Next.js 19 (App Router) + Tailwind CSS v4
- **Workers:** Python scripts executados via shell loop no Docker (a cada 2h)
- **Cache:** Redis (opcional, comentado no docker-compose)
- **Database:** PostgreSQL 15 (Docker / Digital Ocean)
- **Infra:** Vercel (Web) + Digital Ocean (API / Workers / DB)
- **Testes:** Jest + Testing Library (100% dos testes passando)

## 5. DATA SCHEMA (SQLAlchemy/PostgreSQL)

### Table: channels
- id: String (PK - YouTube Channel ID)
- title: String
- thumbnail_url: String
- custom_url: String
- sub_count: BigInt
- view_count: BigInt
- video_count: BigInt
- avg_views_baseline: Float (Média de views dos últimos 10-20 vídeos)
- last_updated: DateTime
- is_deleted: Boolean (True se canal foi excluído)
- deleted_at: DateTime (Data de exclusão)

### Table: videos
- id: String (PK - YouTube Video ID)
- channel_id: String (FK)
- title: String
- published_at: DateTime
- thumbnail_url: String
- last_vph: Float (Último cálculo de Views Per Hour)
- total_views: BigInt
- is_outlier: Boolean (True se VPH > 3x a média do canal)
- is_short: Boolean (True se for Short #short/#shorts no título)

### Table: metrics_history
- id: BigInt (PK)
- video_id: String (FK)
- view_count: BigInt
- collected_at: DateTime (Default: NOW)

### Table: channel_metrics_snapshots
- id: BigInt (PK)
- channel_id: String (FK)
- snapshot_date: Date
- view_count: BigInt
- sub_count: BigInt
- video_count: BigInt

### Table: user_channels
- user_id: UUID (FK)
- channel_id: String (FK)
- category: String (Categoria/nicho atribuído pelo usuário)
- created_at: DateTime

## 6. WORKERS (Automatização)

### Scraper (`workers/scrapers/run.py`)
- Busca vídeos recentes de cada canal rastreado
- Grava em `videos` e `metrics_history`
- Detecta Shorts automaticamente via título
- Atualiza `avg_views_baseline` do canal
- Usa batch requests (50 IDs por vez) para economizar cota YouTube

### Analyzer (`workers/analyzer/run.py`)
- Calcula VPH: `(view_count_atual - view_count_anterior) / horas_decorridas`
- Detecta outliers: `last_vph > 3 × (avg_views_baseline / 24)`
- Atualiza `last_vph` e `is_outlier` na tabela videos
- Salva snapshots diários em `channel_metrics_snapshots`

### Execução
Os workers rodam via `docker-compose.yml`:
- Executam a cada 2h (scraper → analyzer)
- Snapshots job diário (2h da manhã)
- Workers são independentes (não usam Celery, shell loop simples)

## 6. LÓGICA CORE (ENGINE)

### Cálculo de VPH:
O worker deve buscar o `view_count` atual e comparar com o último registro em `metrics_history`.
Fórmula: `(Views_Atual - Views_Anterior) / Tempo_Decorrido_em_Horas`.

### Detecção de Outliers:
Um vídeo é marcado como outlier se o seu `last_vph` for significativamente maior que a `avg_views_baseline` do canal dividida por 24h.

## 8. REQUISITOS DE INFRA (Digital Ocean 4GB)
- Docker Compose com: `api`, `web`, `workers`, `postgres`
- Limitar memória do Worker (max 1.5GB) para não crashar o Droplet
- Batch Requests (50 IDs por vez) já implementados na API do YouTube
- Redis opcional para cache de detalhes de canal (24h)

## 9. DIRETRIZES DE DESENVOLVIMENTO
- Use Clean Architecture
- No Frontend, use Server Components por padrão
- No Backend, use Pydantic para validação de esquemas
- Implemente autenticação JWT para o SaaS
- Mantenha testes atualizados (todos devem passar)
- Adicione migrações Alembic para alterações no banco

## 10. PADRÕES DE FRONTEND (DESIGN SYSTEM)

## 9. PADRÕES DE FRONTEND (DESIGN SYSTEM)

### Stack & Regras de Implementação
- **React 19:** Não usar `forwardRef`. Sempre usar `Named Exports`.
- **Styling:** Tailwind CSS v4 com variáveis CSS (`bg-surface`, `text-foreground`, etc.).
- **Componentes:** Usar `@base-ui/react` para lógica headless (Dialog, Select, Tabs).
- **Variantes:** Usar `tailwind-variants` (tv) e `twMerge` para classes.
- **Identificação:** Todo componente deve ter o atributo `data-slot`.

### Estrutura de Componente Padrão (Exemplo para o Cursor)
```tsx
import { tv, type VariantProps } from 'tailwind-variants'
import { twMerge } from 'tailwind-merge'
import type { ComponentProps } from 'react'

export const componentVariants = tv({
    base: 'focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring',
    variants: {
        variant: {
            primary: 'bg-primary text-primary-foreground',
            surface: 'bg-surface text-foreground border-border'
        }
    }
})

export interface ComponentNameProps extends ComponentProps<'div'>, VariantProps<typeof componentVariants> {}

export function ComponentName({ className, variant, ...props }: ComponentNameProps) {
    return (
        <div 
            data-slot="component-name" 
            className={twMerge(componentVariants({ variant }), className)} 
            {...props} 
        />
    )
}