FROM node:20-alpine AS base
# Instala pnpm via npm para evitar Corepack baixar do registry no build (evita ECONNRESET)
RUN corepack disable && npm install -g pnpm@10

FROM base AS deps
WORKDIR /app
COPY package.json pnpm-lock.yaml* pnpm-workspace.yaml ./
COPY apps/web/package.json ./apps/web/
COPY tsconfig.json ./
# Mitiga falhas de rede/DNS no download do registry durante o build
RUN pnpm config set fetch-retries 10 && \
    pnpm config set fetch-retry-mintimeout 20000 && \
    pnpm config set network-timeout 600000
RUN pnpm install --frozen-lockfile || (sleep 30 && pnpm install --frozen-lockfile) || (sleep 60 && pnpm install --frozen-lockfile)

FROM base AS builder
WORKDIR /app
COPY --from=deps /app/node_modules ./node_modules
COPY --from=deps /app/apps/web/node_modules ./apps/web/node_modules
COPY package.json pnpm-lock.yaml* pnpm-workspace.yaml ./
COPY tsconfig.json ./
COPY apps/web ./apps/web
RUN pnpm --filter web build

FROM base AS runner
WORKDIR /app
ENV NODE_ENV=production
RUN apk add --no-cache wget
RUN addgroup --system --gid 1001 nodejs && adduser --system --uid 1001 nextjs
COPY --from=builder --chown=nextjs:nodejs /app/apps/web/.next/standalone ./
COPY --from=builder --chown=nextjs:nodejs /app/apps/web/.next/static ./apps/web/.next/static
RUN mkdir -p ./apps/web/public
COPY --from=builder --chown=nextjs:nodejs /app/apps/web/public ./apps/web/public
USER nextjs
EXPOSE 3000
ENV PORT=3000
ENV HOSTNAME="0.0.0.0"
CMD ["node", "apps/web/server.js"]
