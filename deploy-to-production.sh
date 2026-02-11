#!/bin/bash
# Script para configurar e fazer deploy do TubeQuant no servidor
# Uso: ./deploy-to-production.sh

set -e

# Configurações - altere para seu servidor
PROD_SERVER="${SERVER_USER:-root}@${SERVER_HOST:-SEU_SERVIDOR}"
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
    echo "📥 Clonando repositório..."
    if ! git clone https://github.com/ciumauri/tubequant.git 2>&1; then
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
    echo "🔄 Repositório já existe, atualizando..."
    cd tubequant
    git fetch origin
    git reset --hard origin/main 2>/dev/null || git reset --hard origin/master 2>/dev/null || true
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
API_PORT=8001
WEB_PORT=3001
NEXT_PUBLIC_SERVER_URL=http://localhost:8001
CORS_ORIGINS=http://localhost:3001,http://web:3000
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
echo "🏥 Health check API: curl http://localhost:8001/health"
echo "🌐 Web: http://localhost:3001"

EOF

echo ""
echo "✅ Script executado com sucesso!"
echo ""
echo "⚠️  PRÓXIMOS PASSOS:"
echo "   1. Configure o arquivo .env no servidor (se ainda não configurou):"
echo "      ssh $PROD_SERVER 'nano $REPO_PATH/.env'"
echo ""
echo "   2. Defina NEXT_PUBLIC_SERVER_URL com a URL pública da API (ex: https://api.seudominio.com)"
echo ""
