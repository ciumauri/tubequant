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
      const { prompt } = await request.json()

      if (!prompt) return json({ error: 'Prompt is required' }, 400)

      // Modelos disponíveis (troque o ID abaixo se quiser):
      // "@cf/blackforestlabs/ux-1-schnell"
      // "@cf/bytedance/stable-diffusion-xl-lightning"
      // "@cf/lykon/dreamshaper-8-lcm"
      // "@cf/stabilityai/stable-diffusion-xl-base-1.0"
      const result = await env.AI.run('@cf/stabilityai/stable-diffusion-xl-base-1.0', {
        prompt,
      })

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
