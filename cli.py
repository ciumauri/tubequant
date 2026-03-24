#!/usr/bin/env python3
"""
Tubequant CLI - Command Line Interface para ingestão massiva de outliers
"""
import argparse
import sys
import os
from pathlib import Path

# Add apps/api to path for imports
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'apps', 'api'))

from app.core.database import SessionLocal
from app.use_cases.ingest_outlier import IngestOutlierUseCase


def process_video(use_case, url, niche, performance_score=0.0):
    """Processa um único vídeo"""
    print(f"[*] Processando: {url}")
    print(f"    Nicho: {niche}")
    print(f"    Performance Score: {performance_score}")
    print("-" * 60)

    try:
        result = use_case.execute(url, niche, performance_score)

        print(f"[✅] SUCESSO!")
        print(f"    Pattern ID: {result['pattern_id']}")
        print(f"    Word Count: {result['word_count']}")
        print(f"    Preview: {result['neutral_preview']}")
        print()

        return True

    except Exception as e:
        print(f"[❌] ERRO: {e}")
        print()
        return False


def process_batch(use_case, file_path):
    """Processa lote de vídeos de um arquivo"""
    print(f"[*] Processando lote do arquivo: {file_path}")
    print("=" * 60)

    success_count = 0
    error_count = 0

    try:
        with open(file_path, "r", encoding="utf-8") as f:
            for line_num, line in enumerate(f, 1):
                line = line.strip()
                if not line or line.startswith("#"):
                    continue

                # Formato esperado: URL,niche,score
                parts = line.split(",")
                if len(parts) < 2:
                    print(f"[⚠️]  Linha {line_num}: Formato inválido - {line}")
                    error_count += 1
                    continue

                url = parts[0].strip()
                niche = parts[1].strip()
                score = float(parts[2]) if len(parts) > 2 else 0.0

                if process_video(use_case, url, niche, score):
                    success_count += 1
                else:
                    error_count += 1

    except FileNotFoundError:
        print(f"[❌] Arquivo não encontrado: {file_path}")
        return

    print("=" * 60)
    print(f"[📊] RESUMO DO PROCESSAMENTO:")
    print(f"    Sucessos: {success_count}")
    print(f"    Erros: {error_count}")
    print(f"    Total: {success_count + error_count}")


def list_patterns(use_case, limit=10):
    """Lista padrões disponíveis no banco"""
    print(f"[*] Listando {limit} padrões mais recentes:")
    print("=" * 60)

    try:
        patterns = use_case.list_patterns(limit)

        if not patterns:
            print("[ℹ️]  Nenhum padrão encontrado no banco.")
            return

        for pattern in patterns:
            print(f"📹 ID: {pattern['id']}")
            print(f"   Video: {pattern['video_id']}")
            print(f"   Nicho: {pattern['niche_original']}")
            print(f"   Words: {pattern['word_count']}")
            print(f"   Score: {pattern['performance_score']}")
            print(f"   Created: {pattern['created_at']}")
            print("-" * 40)

    except Exception as e:
        print(f"[❌] Erro ao listar padrões: {e}")


def main():
    """Função principal da CLI"""
    parser = argparse.ArgumentParser(
        description="Tubequant CLI - Sistema de Ingestão de Outliers",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Exemplos de uso:
  # Processar vídeo único
  python cli.py --user-id 1 --url "https://youtube.com/watch?v=123" --niche "Finanças"

  # Processar lote de vídeos
  python cli.py --user-id 1 --file outliers.txt

  # Listar padrões no banco
  python cli.py --list

Formato do arquivo outliers.txt:
  https://youtube.com/watch?v=123,Finanças,85.5
  https://youtube.com/watch?v=456,Cinema,92.3
  https://youtube.com/watch?v=789,Marketing,78.1
        """
    )

    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--url", type=str, help="URL do vídeo do YouTube")
    group.add_argument("--file", type=str, help="Arquivo com lista de URLs (formato: URL,niche,score)")
    group.add_argument("--list", action="store_true", help="Listar padrões no banco")

    parser.add_argument("--niche", type=str, help="Nicho original do vídeo (requerido com --url)")
    parser.add_argument("--score", type=float, default=0.0, help="Performance score (opcional)")
    parser.add_argument("--limit", type=int, default=10, help="Limite para listagem (padrão: 10)")
    parser.add_argument(
        "--user-id",
        type=str,
        default="1",
        help="ID do usuário cujas chaves de API serão usadas (padrão: 1)",
    )

    args = parser.parse_args()

    if args.url and not args.niche:
        parser.error("--niche é obrigatório quando usando --url")

    try:
        db = SessionLocal()
        use_case = IngestOutlierUseCase(db=db, user_id=args.user_id)

        print("🚀 TUBEQUANT CLI - Sistema de Ingestão de Outliers")
        print("=" * 60)

        if args.url:
            process_video(use_case, args.url, args.niche, args.score)
        elif args.file:
            process_batch(use_case, args.file)
        elif args.list:
            list_patterns(use_case, args.limit)

        db.close()

    except Exception as e:
        print(f"[❌] Erro de inicialização: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()
