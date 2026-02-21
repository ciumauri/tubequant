# Fase 7 — Checklist de validação (não-regressão)

Referência: item 46 do Plano de Refatoração Starter.

---

## Itens a confirmar

| # | Item | Verificado | Notas |
|---|------|------------|--------|
| 1 | É possível rodar **scoring (Starter)** sem banco (com dados injetados). | ☐ | Ex.: testes unitários do calculator com mocks; worker de scoring com repositórios fake. |
| 2 | É possível rodar **planner (Starter)** sem API HTTP. | ☐ | Use cases e serviços chamados diretamente; testes de integração sem levantar servidor. |
| 3 | É possível **trocar estratégia de scoring** sem alterar worker. | ☐ | Calculator injetável / configurável; worker usa interface única de scoring. |
| 4 | **Feature flag ou plano (LLM / Pro)** não impacta domínio principal: Starter continua testável sem LLM. | ☐ | Domínio Starter não depende de LLM; Pro/LLM em camada de aplicação ou módulo separado. |
| 5 | **Rotas Pro** (dashboard, discovery, ranking, etc.) funcionam via use cases e sem lógica de negócio nos controllers. | ☐ | Controllers apenas orquestram; regras em use cases/serviços. |
| 6 | **Frontend** continua funcionando com a mesma separação visual Starter vs Pro (sidebar), com backend refatorado por domínio. | ☐ | Nenhum regresso nos fluxos leigo e creator. |

---

## Critério de conclusão

- [ ] Todos os itens acima verificados.
- [ ] Nenhum regresso nos fluxos **leigo** (Starter) e **creator** (Pro).
- [ ] Checklist assinado (data e responsável).

**Data da validação:** _______________  
**Responsável:** _______________
