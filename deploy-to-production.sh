#!/bin/bash
# Script para configurar e fazer deploy do TubeQuant no servidor
# Uso: ./deploy-to-production.sh
#
# Mesmo servidor do photo-events: usa -f docker-compose.tubequant.yml (só mexe
# nos containers tubequant-*). API na porta 8002 por padrão (photo-events usa 8001).

set -e

# Configurações - altere para seu servidor
PROD_SERVER="${SERVER_USER:-deploy}@${SERVER_HOST:-SEU_SERVIDOR}"
REPO_URL="git@github.com:ciumauri/tubequant.git"
REPO_PATH="/opt/repositories/tubequant"

echo "🚀 Configurando TubeQuant no servidor..."
echo "📦 Repositório: $REPO_URL"
echo "📁 Caminho: $REPO_PATH"
echo ""

# Conectar no servidor e executar setup
ssh $PROD_SERVER << EOF
set -e

REPO_PATH="/opt/repositories/tubequant"

echo "📋 Criando diretório..."
mkdir -p /opt/repositories
cd /opt/repositories

# Adicionar GitHub ao known_hosts
if ! grep -q "github.com" ~/.ssh/known_hosts 2>/dev/null; then
    echo "🔑 Adicionando GitHub ao known_hosts..."
    ssh-keyscan github.com >> ~/.ssh/known_hosts 2>/dev/null || true
fi

# Clonar repositório se não existir
if [ ! -d "tubequant" ]; then
    echo "📥 Clonando repositório (SSH)..."
    if ! git clone git@github.com:ciumauri/tubequant.git 2>&1; then
        echo ""
        echo "⚠️  Erro ao clonar repositório!"
        echo "   O repositório pode ser privado ou requer autenticação."
        echo ""
        echo "📝 Opções:"
        echo "   1. Configurar chave SSH no servidor"
        echo "   2. git clone https://\${GITHUB_TOKEN}@github.com/ciumauri/tubequant.git"
        echo "   Ou copie os arquivos manualmente para: \$REPO_PATH"
        exit 1
    fi
    echo "✅ Repositório clonado com sucesso"
else
    echo "🔄 Repositório já existe, atualizando (main/master)..."
    cd tubequant
    git config --global --add safe.directory /opt/repositories/tubequant 2>/dev/null || true
    if ! git fetch origin; then
        echo "❌ git fetch falhou!"
        exit 1
    fi
    if git show-ref -q refs/remotes/origin/main; then B=main; else B=master; fi
    if ! git reset --hard origin/$B; then
        echo "❌ git reset falhou!"
        exit 1
    fi
    cd ..
fi

cd \$REPO_PATH

# Verificar se docker-compose.tubequant.yml existe
if [ ! -f "docker-compose.tubequant.yml" ]; then
    echo "❌ Erro: docker-compose.tubequant.yml não encontrado!"
    exit 1
fi

# Criar .env se não existir
if [ ! -f ".env" ]; then
    echo "📝 Criando .env básico..."
    cat > .env << 'ENVEOF'
POSTGRES_USER=tubequant_user
POSTGRES_PASSWORD=CHANGE_ME_STRONG_PASSWORD
POSTGRES_DB=tubequant
SECRET_KEY=CHANGE_ME_STRONG_SECRET_KEY
DEBUG=false
API_PORT=8002
CORS_ORIGINS=https://tubequant.vercel.app
JOBS_TOKEN=
ENVEOF
    echo "⚠️  IMPORTANTE: Configure o arquivo .env antes de continuar!"
    echo "   nano \$REPO_PATH/.env"
    exit 0
fi

echo "🔨 Fazendo build e iniciando containers..."
if command -v docker-compose >/dev/null 2>&1; then
  DC="docker-compose"
else
  DC="docker compose"
fi

\$DC -f docker-compose.tubequant.yml down 2>/dev/null || true
\$DC -f docker-compose.tubequant.yml up -d --build

echo "⏳ Aguardando containers iniciarem..."
sleep 20

echo "📊 Status dos containers:"
\$DC -f docker-compose.tubequant.yml ps

echo ""
echo "✅ Deploy concluído!"
echo "📝 Para ver logs: cd \$REPO_PATH && \$DC -f docker-compose.tubequant.yml logs -f"
echo "🏥 Health check API: curl http://localhost:8002/health"
echo "🌐 Front: Vercel (configure CORS_ORIGINS com a URL do app)"

EOF

echo ""
echo "✅ Script executado com sucesso!"
echo ""
echo "⚠️  PRÓXIMOS PASSOS:"
echo "   1. Configure o arquivo .env no servidor (se ainda não configurou):"
echo "      ssh $PROD_SERVER 'nano $REPO_PATH/.env'"
echo ""
echo "   2. CORS_ORIGINS já aponta para https://tubequant.vercel.app; ajuste no .env se usar outro domínio"
echo ""
