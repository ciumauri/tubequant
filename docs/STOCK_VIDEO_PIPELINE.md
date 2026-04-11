# Pipeline de vídeo com stock (B-roll real)

Este documento descreve o módulo **`services/stock_video`** e o worker **`stock_video_worker`**: geração de um **vídeo final a partir de clipes de vídeo** (Pexels, Pixabay, Freepik — ordem **aleatória** entre as chaves configuradas, com fallback) + **narração em áudio**, usando **FFmpeg** na montagem.

> **Não confundir** com [`VIDEO_GENERATION_JSON.md`](./VIDEO_GENERATION_JSON.md): esse fluxo é o **Kit Viral / API** `POST /api/video/generate-from-json`, que monta MP4 a partir de **imagens** (URLs) + zoom Ken Burns + MoviePy, com fila Celery/RunPod.

---

## Visão geral

| Aspeto | Stock pipeline (`services/stock_video`) | Engine JSON (`apps/api` + `video/`) |
|--------|----------------------------------------|-------------------------------------|
| Entrada | Roteiro JSON com `segments` (texto + duração) + ficheiros em disco | Array de grupos/cenas com `type: "image"` |
| B-roll | Vídeos stock (download) | Imagens estáticas |
| Áudio | Ficheiro local (narration) | Path em `storage/audio` ou só legendas |
| Orquestração | CLI + `workers/stock_video_worker.py` | API FastAPI + Celery / RunPod |
| Integração web | Painel **Admin → Vídeo** (status + doc); execução ainda por servidor/CLI | Botão **Gerar vídeo final** no Kit Viral |

---

## Componentes (código)

```
services/stock_video/
├── scene_generator.py      # Roteiro → cenas; keywords; stock vs fallback
├── stock_provider.py       # Pexels / Pixabay / Freepik (ordem aleatória + fallback)
├── stock_video_service.py  # Facade de pesquisa
├── video_downloader.py     # Download dos clipes
├── video_assembler.py      # FFmpeg: concat / crossfade + mux áudio
├── video_assembler_service.py
└── __init__.py

workers/stock_video_worker.py   # process | test (lock + task JSON)
```

---

## Variáveis de ambiente

| Variável | Uso |
|----------|-----|
| `PEXELS_API_KEY` | API Pexels (vídeo stock) |
| `PIXABAY_API_KEY` | API Pixabay (vídeo stock) |

Sem chaves, a pesquisa stock falha ou cai em fallback (conforme lógica em `SceneGenerator`).

---

## Formato do roteiro (`script_path`)

Ficheiro JSON com **`segments`**: cada item com `text` (narração) e `duration` (segundos).

```json
{
  "segments": [
    { "text": "Primeira fala do roteiro.", "duration": 5 },
    { "text": "Segunda cena.", "duration": 4.5 }
  ]
}
```

O `SceneGenerator.generate_scenes_from_script` lê este ficheiro e cria objetos `Scene` por segmento.

---

## Tarefa do worker (`process`)

Exemplo `task.json`:

```json
{
  "user_id": "local-test",
  "script_path": "/caminho/absoluto/para/script.json",
  "audio_path": "/caminho/absoluto/para/narracao.mp3",
  "output_filename": "final_stock.mp4"
}
```

### Comandos

Na raiz do repositório (com `.env` carregado se existir):

```bash
# Testar conectividade Pexels/Pixabay
python workers/stock_video_worker.py test

# Processar tarefa
python workers/stock_video_worker.py process task.json
```

Saídas típicas: clipes em `assets/scenes/` (ou `temp_dir`), vídeo final em `generated_videos/`, guia em `generated_videos/production_guide_<user_id>.json`.

---

## Docker

O `docker-compose.yml` define o serviço **`stock_video_worker`** (imagem separada). Não é o mesmo contentor que o **`video_worker`** (Celery do `generate-from-json`).

---

## Testes automatizados

Testes em `tests/test_stock_video_pipeline.py` (pytest na raiz do monorepo) cobrem parsing do roteiro, estatísticas e contrato básico de `Scene`, sem chamar APIs externas nem FFmpeg.

```bash
cd /caminho/do/tubequant
pytest tests/test_stock_video_pipeline.py -v
```

---

## Roadmap sugerido

- Enfileirar jobs stock na mesma filosofia que `VideoGenerationTask` (API + polling).
- Upload do MP4 final para R2 e ligação ao plano de conteúdo (paridade com Kit Viral).
- Testes de integração com FFmpeg opcionais (CI com `ffmpeg` instalado).

---

## Relação com `scene_animator`

O diretório `services/scene_animator/` foi descontinuado (SVD/GPU). Ver `services/scene_animator/README.md`. O pipeline stock **não** depende disso.
