// YESSA 그림 공장: POST {prompt, seed, steps} → {image: base64 jpeg}
// 열쇠(IMG_KEY)가 맞아야만 그려요. 모델: FLUX.1 schnell (Apache-2.0, 상업 이용 가능)
export default {
  async fetch(req, env) {
    if (req.method !== "POST") return new Response("YESSA image worker", { status: 200 });
    if (req.headers.get("x-key") !== env.IMG_KEY) return new Response("forbidden", { status: 403 });
    let body;
    try { body = await req.json(); } catch { return new Response("bad json", { status: 400 }); }
    const prompt = String(body.prompt || "").slice(0, 2000);
    if (!prompt) return new Response("no prompt", { status: 400 });
    const input = { prompt, steps: Math.min(8, Math.max(1, Number(body.steps) || 4)) };
    if (Number.isInteger(body.seed)) input.seed = body.seed;
    try {
      const out = await env.AI.run("@cf/black-forest-labs/flux-1-schnell", input);
      return Response.json({ image: out.image });
    } catch (e) {
      return Response.json({ error: String(e && e.message || e) }, { status: 502 });
    }
  },
};
