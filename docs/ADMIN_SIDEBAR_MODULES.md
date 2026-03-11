# Admin — Módulos do menu (sidebar)

Permite que administradores definam **quem vê cada item do menu lateral** (sidebar): todos os usuários, apenas admins (modo teste) ou ninguém (oculto). Útil para funcionalidades em desenvolvimento ou em rollout gradual.

---

## Onde configurar

- **Rota:** `/dashboard/admin-modules`
- **Acesso:** apenas usuários com role **ADMIN**. O item aparece no menu lateral em **Admin** → **Módulos do menu** (ou "Admin – Módulos do menu").
- **Frontend:** `apps/web/app/dashboard/admin-modules/page.tsx` (rota) e `apps/web/components/dashboard/admin-modules-page.tsx` (componente).

---

## Opções de visibilidade

| Valor     | Comportamento |
|----------|----------------|
| **Ativo (todos)** | O item do menu é exibido para **todos** os usuários. |
| **Teste (só admin)** | O item é exibido **apenas para usuários com role ADMIN**. Use para funcionalidades em teste ou em implementação. |
| **Oculto** | O item **não aparece** para ninguém. |

Após alterar, clique em **Salvar** para persistir. O sidebar recarrega o mapa de visibilidade ao montar (GET) e aplica o filtro por página.

---

## Backend

- **Tabela:** `sidebar_module_visibility`  
  - `page_id` (PK): identificador da página (ex.: `dashboard`, `music-studio`, `banco-titulos`).  
  - `visibility`: `active` | `test` | `hidden`.

- **Migration:** `apps/api/alembic/versions/035_sidebar_module_visibility.py`  
  - Cria a tabela e insere todos os `page_id` com visibilidade `active` por padrão.

- **APIs:**
  - **GET** `/api/sidebar-modules` — Retorna o mapa `page_id → visibility`. Qualquer usuário autenticado pode chamar (o front usa para filtrar os itens que exibe).
  - **PUT** `/api/admin/sidebar-modules` — Atualiza a visibilidade. **Requer role ADMIN.** Body: `{ "modules": { "page_id": "active"|"test"|"hidden", ... } }`.

- **Arquivos:**  
  - `apps/api/app/api/sidebar_modules.py` — GET.  
  - `apps/api/app/api/admin.py` — PUT (rota `/sidebar-modules`).  
  - `apps/api/app/models/sidebar_module_visibility.py` — Model SQLAlchemy.

---

## Lista de page_ids

Os `page_id` editáveis são os do menu Creator + Ferramentas + Config + Suporte (não incluem as páginas do próprio Admin, que são sempre visíveis para admins):

- Creator: `dashboard`, `my-launches`, `keyword-analyzer`, `niches`, `explorar-nichos`, `channel-stats`, `insights`, `ranking`
- Ferramentas: `banco-titulos`, `channel-discovery`, `rastreador-canais`, `gerador-conteudo`, `music-studio`, `earnings-estimator`
- Config/Suporte: `billing`, `configuracoes`, `ajuda`

A lista está definida em `ALL_PAGE_IDS` em `sidebar_modules.py` e em `ADMIN_SIDEBAR_PAGE_IDS` em `admin.py` (devem ser iguais).

---

## Referências

- Sidebar: `apps/web/components/dashboard/sidebar.tsx` — `getSidebarModules()`, `filterNavGroupsByVisibility()`, `visibilityMap`.
- Cliente API: `apps/web/lib/api/sidebar-modules.ts` — `getSidebarModules()`, `updateSidebarModules()`.
