/**
 * Cloudflare Worker: API de geração de imagens com Workers AI (até 100k chamadas/dia no free tier).
 * Ref: https://github.com/syednomishah/cloudflare-image-worker
 * Deploy: npx wrangler deploy (na pasta workers/cloudflare-image)
 */
function json(data, status = 200) {
  return new Response(JSON.stringify(data), {
    status,
    headers: { 'Content-Type': 'application/json' },
  })
}

export default {
  async fetch(request, env) {
    const apiKey = env.CLOUDFLARE_IMAGE_WORKER_API_KEY
    const url = new URL(request.url)
    const auth = request.headers.get('Authorization')

    if (auth !== `Bearer ${apiKey}`) {
      return json({ error: 'Unauthorized' }, 401)
    }

    if (request.method !== 'POST' || url.pathname !== '/') {
      return json({ error: 'Not allowed' }, 405)
    }

    // Sem binding [ai] binding = "AI" no wrangler.toml + redeploy, env.AI fica undefined.
    if (!env.AI || typeof env.AI.run !== 'function') {
      return json(
        {
          error: 'Workers AI not bound',
          details:
            'env.AI is missing. In wrangler.toml add [ai] with binding = "AI", enable Workers AI in the Cloudflare dashboard (Workers & Pages → AI), then run npm run deploy again.',
        },
        503
      )
    }

    try {
      const payload = await request.json()
      const { prompt, model: modelId, width: w, height: h, aspect_ratio: aspectRatio } = payload || {}

      if (!prompt) return json({ error: 'Prompt is required' }, 400)

      // Proporções comuns (width x height). Default 16:9 para vídeo.
      const RATIOS = { '16:9': [1024, 576], '9:16': [576, 1024], '1:1': [1024, 1024] }
      let width = typeof w === 'number' && w >= 256 && w <= 2048 ? Math.round(w) : null
      let height = typeof h === 'number' && h >= 256 && h <= 2048 ? Math.round(h) : null
      if ((!width || !height) && typeof aspectRatio === 'string' && RATIOS[aspectRatio]) {
        ;[width, height] = RATIOS[aspectRatio]
      }
      if (!width || !height) {
        ;[width, height] = RATIOS['16:9']
      }

      // Modelo: usa o enviado no body (qualquer ID do Workers AI) ou fallback.
      const chosen = typeof modelId === 'string' && modelId.trim()
        ? modelId.trim()
        : '@cf/black-forest-labs/flux-1-schnell'

      const inputs = { prompt, width, height }
      const result = await env.AI.run(chosen, inputs)

      // Alguns modelos (ex: flux-1-schnell) retornam { image: "base64..." }; outros retornam ReadableStream/ArrayBuffer.
      let body
      if (result && typeof result === 'object' && typeof result.image === 'string') {
        const b64 = result.image.replace(/^data:image\/\w+;base64,/, '')
        const binary = Uint8Array.from(atob(b64), (c) => c.charCodeAt(0))
        body = binary.buffer
      } else if (result instanceof ArrayBuffer) {
        body = result
      } else if (result && typeof result.getReader === 'function') {
        return new Response(result, { headers: { 'Content-Type': 'image/jpeg' } })
      } else {
        return json({ error: 'Unexpected AI response format', got: typeof result }, 500)
      }
      return new Response(body, {
        headers: { 'Content-Type': 'image/jpeg' },
      })
    } catch (err) {
      return json(
        { error: 'Failed to generate image', details: err?.message ?? String(err) },
        500
      )
    }
  },
}
