# Jobs Agendados

Este documento descreve os endpoints de jobs agendados disponíveis na API.

## Atualização de Snapshots Diários

### Endpoint
`POST /api/channels/jobs/update-snapshots`

### Descrição
Atualiza os snapshots diários de métricas para todos os canais rastreados. Este endpoint deve ser chamado periodicamente (recomendado: uma vez por dia) para manter os dados de crescimento atualizados.

### Autenticação
Protegido por token via header `X-Jobs-Token`. Configure a variável `JOBS_TOKEN` no arquivo `.env`:

```env
JOBS_TOKEN=seu-token-secreto-aqui
```

### Exemplo de Uso

#### Via curl
```bash
curl -X POST \
  -H "X-Jobs-Token: seu-token-secreto-aqui" \
  http://localhost:8001/api/channels/jobs/update-snapshots
```

#### Via cron (Docker)
Adicione ao crontab do host ou use um container separado:

```bash
# Executa diariamente às 2h da manhã
0 2 * * * curl -X POST -H "X-Jobs-Token: seu-token-secreto-aqui" http://tubequant-api:8000/api/channels/jobs/update-snapshots
```

#### Via docker-compose (healthcheck ou script)
Você pode criar um serviço separado no `docker-compose.yml`:

```yaml
snapshots-job:
  image: curlimages/curl:latest
  depends_on:
    - api
  command: >
    sh -c "
    while true; do
      sleep 86400
      curl -X POST -H 'X-Jobs-Token: ${JOBS_TOKEN}' http://api:8000/api/channels/jobs/update-snapshots
    done
    "
  networks:
    - tubequant-network
```

### Resposta

#### Sucesso (200 OK)
```json
{
  "updated": 15,
  "failed": 0,
  "errors": []
}
```

#### Erro de Autenticação (401 Unauthorized)
```json
{
  "detail": "Token inválido"
}
```

### Comportamento
- Atualiza `view_count`, `sub_count` e `video_count` de cada canal via YouTube Data API
- Cria ou atualiza snapshot do dia atual na tabela `channel_metrics_snapshots`
- Retorna estatísticas de quantos canais foram atualizados com sucesso e quantos falharam
- Em caso de erro em um canal específico, continua processando os demais

### Notas
- Este endpoint consome quota da YouTube Data API (aproximadamente 1 unidade por canal)
- Recomenda-se executar durante horários de baixo tráfego (ex.: madrugada)
- Se um canal falhar, o erro será registrado no array `errors` da resposta
