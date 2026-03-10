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

    try {
      const body = await request.json()
      const { prompt, model: modelId, width: w, height: h, aspect_ratio: aspectRatio } = body || {}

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

      // Lista completa de modelos Workers AI (text-to-image, img2img, inpainting):
      // @cf/stabilityai/stable-diffusion-xl-base-1.0
      // @cf/runwayml/stable-diffusion-v1-5-inpainting  (exige image + mask)
      // @cf/runwayml/stable-diffusion-v1-5-img2img     (exige image)
      // @cf/lykon/dreamshaper-8-lcm
      // @cf/bytedance/stable-diffusion-xl-lightning
      // @cf/black-forest-labs/flux-1-schnell
      // @cf/leonardo/phoenix-1.0
      // @cf/leonardo/lucid-origin
      // @cf/black-forest-labs/flux-2-dev
      // @cf/black-forest-labs/flux-2-klein-4b
      // @cf/black-forest-labs/flux-2-klein-9b
      const ALLOWED = [
        '@cf/stabilityai/stable-diffusion-xl-base-1.0',
        '@cf/runwayml/stable-diffusion-v1-5-inpainting',
        '@cf/runwayml/stable-diffusion-v1-5-img2img',
        '@cf/lykon/dreamshaper-8-lcm',
        '@cf/bytedance/stable-diffusion-xl-lightning',
        '@cf/black-forest-labs/flux-1-schnell',
        '@cf/leonardo/phoenix-1.0',
        '@cf/leonardo/lucid-origin',
        '@cf/black-forest-labs/flux-2-dev',
        '@cf/black-forest-labs/flux-2-klein-4b',
        '@cf/black-forest-labs/flux-2-klein-9b',
      ]
      const chosen = (typeof modelId === 'string' && modelId.trim() && ALLOWED.includes(modelId.trim()))
        ? modelId.trim()
        : '@cf/black-forest-labs/flux-1-schnell'

      const inputs = { prompt, width, height }
      const result = await env.AI.run(chosen, inputs)

      return new Response(result, {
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
