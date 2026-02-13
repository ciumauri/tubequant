# Starter para usuário leigo — sem precisar de dados do YouTube

## Resposta direta

O **Starter** (e Planos de Conteúdo) **não usam** canais nem vídeos do YouTube do usuário. O leigo **pode usar o sistema sem ter adicionado nenhum canal**.

O que o Starter usa:
- **Nichos e subnichos** cadastrados no banco (dados iniciais = seed).
- **Recomendações** = lista de nichos/subnichos com score (vinda do banco).
- **Geração de plano** = nicho + subnicho + formato (ex.: Shorts) + IA/templates.

Ou seja: **não depende de YouTube API** nem de “Rastreador de Canais” para o fluxo leigo funcionar.

---

## O que precisa estar configurado (para o leigo conseguir usar)

1. **Seed do Starter no backend**  
   Se o banco não tiver nichos e subnichos, a tela de recomendações volta vazia e o usuário não tem o que escolher.

   **Como garantir:** rodar o seed após o deploy (ou incluir no script de subida):

   ```bash
   # Exemplo com Docker
   docker-compose exec api python app/scripts/seed_starter_data.py
   ```

   Em produção, o ideal é rodar o seed **uma vez** após a primeira migração (ou incluir no entrypoint do container da API).

2. **Usuário leigo:**  
   - Acessa o app → faz login.  
   - Vai em **Starter AI** (ou **Planos de Conteúdo** → “Ir para Starter AI” se não tiver plano).  
   - Preenche objetivo, tempo, país, idioma → **Gerar recomendações**.  
   - Escolhe um **nicho** e um **subnicho** → escolhe formato → **Gerar plano**.  
   - Recebe o plano de 7 (ou 30) dias com título/roteiro por dia.  
   - Em **Planos de Conteúdo** pode usar “Novo plano rápido” (7 dias, Shorts, tempo) sem passar de novo pelo wizard.

Nenhum passo exige “adicionar canal” ou “atualizar dashboard”. Os dados do YouTube são usados só no **Rastreador** e no **Dashboard** (resumo/outliers).

---

## Resumo para deploy / suporte

| Pergunta | Resposta |
|----------|----------|
| O leigo precisa ter canais adicionados? | **Não.** |
| O Starter usa API do YouTube? | **Não.** Usa nichos/subnichos do banco + geração de plano (IA/templates). |
| Por que às vezes não aparecem nichos? | Porque o **seed do Starter** não foi executado no banco. Rodar `seed_starter_data.py`. |
| Onde o usuário leigo começa? | **Starter AI** ou **Planos de Conteúdo** → “Ir para Starter AI” → Gerar recomendações → escolher nicho/subnicho → Gerar plano. |

Assim o usuário leigo consegue usar o sistema no Starter **sem dados do YouTube**; basta que o backend tenha sido “plantado” com o seed dos nichos.

---

## Fallback no backend (sem seed completo)

Se a tabela de **scores** estiver vazia (seed de scores não rodou), o backend tenta um fallback:
- Retorna **nichos** da tabela `niches` (até 10), sem score.
- Retorna **subnichos** desses nichos (até 15), sem score.

Assim, se pelo menos os nichos e subnichos tiverem sido criados (por seed parcial ou outro meio), o leigo ainda vê opções para escolher. O front mostra mensagem amigável e botão “Ir para Planos de Conteúdo” quando não há nenhum nicho.
