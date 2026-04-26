import logging
from typing import Any, Dict, Optional
from sqlalchemy.orm import Session

logger = logging.getLogger(__name__)


class LLMGateway:
    """
    Gateway para comunicação com LLMs via HybridLLMService.

    Requer db e user_id para resolver as chaves de API do usuário (BYOK).
    Ambos são injetados pelo caso de uso que instancia esta classe.
    """

    def __init__(self, db: Session, user_id: str):
        self.db = db
        self.user_id = user_id
        # Última chamada BYOK bem-sucedida (o pipeline Expert faz várias; isto reflete a última).
        self.last_byok_meta: Dict[str, Any] = {}

    def ask(
        self,
        prompt: str,
        temperature: float = 0.3,
        provider: Optional[str] = None,
        system_instruction: Optional[str] = None,
        *,
        request_type: Optional[str] = None,
    ) -> str:
        """
        Envia prompt para LLM e retorna resposta (ordem = fila BYOK nas Configurações).

        Quando `system_instruction` é informado, ele vai para o canal nativo do provedor
        (system em OpenAI/Groq, systemInstruction no Gemini), e `prompt` deve ser só a tarefa —
        isola o “contrato” do nicho/idioma do texto variável a cada passo.

        `request_type`: classifica o pedido para roteamento Groq vs outros (default: outlier_processing).
        """
        try:
            from app.api.llm import get_llm_service

            llm_service = get_llm_service(self.db)
            result = llm_service.generate_content(
                user_id=self.user_id,
                prompt=prompt,
                request_type=request_type or "outlier_processing",
                provider=provider,
                model=None,
                temperature=temperature,
                max_tokens=4000,
                system_instruction=system_instruction,
            )

            content = result.get("content", "").strip()
            if not content:
                raise Exception("LLM retornou resposta vazia")

            self.last_byok_meta = {
                "byok_provider": result.get("provider"),
                "byok_model": result.get("model"),
                "byok_config_id": result.get("config_id"),
                "response_time_ms": result.get("response_time_ms"),
                "tokens_used": result.get("tokens_used"),
            }
            return content

        except Exception as e:
            logger.error(f"Erro na chamada LLM: {e}")
            raise Exception(f"Falha na comunicação com LLM: {e}")

    def neutralize_transcript(self, raw_transcript: str, original_niche: str) -> str:
        """Usa LLM para neutralizar transcrição e criar esqueleto lógico."""
        prompt = f"""### ROLE: TUBEQUANT NEUTRALIZER ENGINE ###
Extraia o ESQUELETO LÓGICO desta transcrição para um banco de dados determinístico.

REGRAS:
1. SUBSTITUA nomes de nicho, marcas e produtos por {{ITEM}}, {{CONCEITO}} ou {{ATIVO}}.
2. SUBSTITUA números por {{VALOR}}.
3. MANTENHA a pontuação, as conjunções e o ritmo das frases exatamente como o original.
4. IGNORE o assunto original ({original_niche}) e foque apenas na ESTRUTURA da argumentação.
5. Use {{PROVA}} para evidências/dados e {{ERRO}} para erros comuns.
6. Use {{IMPACTO}} para resultados positivos e {{IMPACTO_NEGATIVO}} para negativos.

EXEMPLOS:
- "Se o piloto não checar o flap, o avião cai." -> "Se o {{PROFISSIONAL}} não checar o {{CONCEITO}}, o {{ATIVO}} {{IMPACTO_NEGATIVO}}."
- "Ganhei 50k com essa estratégia" -> "{{PROFISSIONAL}} ganhou {{VALOR}} com essa {{ESTRATEGIA}}"
- "O grande segredo é ter disciplina" -> "O grande {{CONCEITO}} é ter {{ATRIBUTO}}"

TRANSCRIÇÃO ORIGINAL:
{raw_transcript}

RESPOSTA (APENAS o esqueleto neutralizado):"""

        return self.ask(prompt, temperature=0.2)

    def fill_pattern(
        self,
        neutral_structure: str,
        user_niche: str,
        topic: str,
        hook_style: str,
    ) -> str:
        """Preenche esqueleto neutro com conteúdo do nicho do usuário."""
        prompt = f"""### ROLE: TUBEQUANT SCRIPT ARCHITECT ###
Você é um motor de preenchimento de padrões de alta performance.
Sua saída deve ser um roteiro final, direto ao ponto, no estilo COLD READING.

[DADOS DE EXECUÇÃO]
- NICHO DO USUÁRIO: {user_niche}
- TÓPICO ESPECÍFICO: {topic}
- ESTILO DE GANCHO: {hook_style}

[TEMPLATE DETERMINÍSTICO (RESPEITE A ESTRUTURA EXATA)]
{neutral_structure}

[REGRAS CRÍTICAS]
1. PREENCHA cada {{placeholder}} com terminologia técnica real de {user_niche}.
2. ZERO AVIAÇÃO/CINEMA: É terminantemente proibido usar metáforas de aviões, voos, câmeras ou YouTube.
3. Se o template pede {{PROVA}}, use um dado numérico ou cenário real de {topic}.
4. Mantenha o tom brutalmente honesto: sem "Olá", "Bem-vindos" ou "No vídeo de hoje".
5. Comece imediatamente com o Gancho {hook_style}.
6. Preserve o ritmo e a cadência das frases do template.

[RESPOSTA - APENAS O TEXTO DO ROTEIRO FINAL]:"""

        return self.ask(prompt, temperature=0.3)
