"""
Divide textos longos em chunks respeitando pontuação (., !, ?, ;).
Evita cortes no meio de frases e mantém a entonação da narração.
"""
import re
from typing import List


class TextSplitterService:
    """
    Divide textos em pedaços (chunks) respeitando o fim de sentenças.
    Nenhum chunk excede max_chars (evita timeout e limite da API).
    """

    @staticmethod
    def split_by_sentences(text: str, max_chars: int = 1500) -> List[str]:
        """
        Quebra o texto em sentenças completas (., !, ?, ;) sem ultrapassar max_chars.

        Args:
            text: Texto a ser dividido.
            max_chars: Limite de caracteres por chunk (default 1500).

        Returns:
            Lista de strings, cada uma com no máximo max_chars.
        """
        text = (text or "").strip()
        if not text:
            return []
        if len(text) <= max_chars:
            return [text]

        # Fim de sentença mantendo a pontuação
        sentences = re.split(r"(?<=[.!?;])\s+", text)
        chunks: List[str] = []
        current_chunk = ""

        for sentence in sentences:
            sentence = sentence.strip()
            if not sentence:
                continue

            # Sentença maior que o limite: quebra por vírgula ou espaço
            if len(sentence) > max_chars:
                if current_chunk:
                    chunks.append(current_chunk.strip())
                    current_chunk = ""
                sub_parts = re.split(r"(?<=[,])\s+", sentence)
                for part in sub_parts:
                    part = part.strip()
                    if not part:
                        continue
                    if len(part) > max_chars:
                        # Parte gigante: quebra forçada por max_chars
                        for i in range(0, len(part), max_chars):
                            chunks.append(part[i : i + max_chars].strip())
                    elif current_chunk and len(current_chunk) + len(part) + 1 > max_chars:
                        chunks.append(current_chunk.strip())
                        current_chunk = part
                    else:
                        current_chunk += (" " if current_chunk else "") + part
                continue

            if len(current_chunk) + len(sentence) + 1 <= max_chars:
                current_chunk += (" " if current_chunk else "") + sentence
            else:
                if current_chunk:
                    chunks.append(current_chunk.strip())
                current_chunk = sentence

        if current_chunk:
            chunks.append(current_chunk.strip())

        return chunks
