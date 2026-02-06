# @tubequant/database

Camada de dados do TubeQuant.

- **Modelos:** SQLAlchemy (User, Channel, Video, MetricsHistory) e migrations Alembic ficam em `apps/api`.
- Este pacote existe para alinhar à estrutura monorepo (tubehunt-clone); a API é a única consumidora do banco por enquanto.

Para adicionar um pacote Python compartilhado (ex.: schemas ou modelos extraídos), use este diretório.
