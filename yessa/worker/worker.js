// YESSA 그림 공장: POST {prompt, model?, steps?, width?, height?, seed?, images?: [base64 jpeg/png]}
//  → {image: base64}
// model: "schnell"(기본, FLUX.1 schnell) / "flux2"(FLUX.2 dev, 참고 사진으로 같은 얼굴 유지) / "klein"(FLUX.2 klein 9B)
// 열쇠(IMG_KEY)가 맞아야만 그려요. Workers AI 무료 사용량 안에서만 돌아가요.
const MODELS = {
  schnell: "@cf/black-forest-labs/flux-1-schnell",
  flux2: "@cf/black-forest-labs/flux-2-dev",
  klein: "@cf/black-forest-labs/flux-2-klein-9b",
};

function b64ToBlob(b64) {
  const bin = atob(b64);
  const u = new Uint8Array(bin.length);
  for (let i = 0; i < bin.length; i++) u[i] = bin.charCodeAt(i);
  return new Blob([u], { type: "image/jpeg" });
}

export default {
  async fetch(req, env) {
    if (req.method !== "POST") return new Response("YESSA image worker", { status: 200 });
    if (req.headers.get("x-key") !== env.IMG_KEY) return new Response("forbidden", { status: 403 });
    let body;
    try { body = await req.json(); } catch { return new Response("bad json", { status: 400 }); }
    const prompt = String(body.prompt || "").slice(0, 2000);
    if (!prompt) return new Response("no prompt", { status: 400 });
    const key = MODELS[body.model] ? body.model : "schnell";
    try {
      let out;
      if (key === "schnell") {
        out = await env.AI.run(MODELS.schnell, { prompt, steps: Math.min(8, Math.max(1, Number(body.steps) || 4)) });
      } else {
        const form = new FormData();
        form.append("prompt", prompt);
        form.append("width", String(body.width || 1024));
        form.append("height", String(body.height || 1024));
        if (body.steps) form.append("steps", String(body.steps));
        if (Number.isInteger(body.seed)) form.append("seed", String(body.seed));
        (body.images || []).slice(0, 4).forEach((b, i) => form.append(`input_image_${i}`, b64ToBlob(b)));
        const fr = new Response(form);
        out = await env.AI.run(MODELS[key], {
          multipart: { body: fr.body, contentType: fr.headers.get("content-type") },
        });
      }
      return Response.json({ image: out.image, model: key });
    } catch (e) {
      return Response.json({ error: String(e && e.message || e) }, { status: 502 });
    }
  },
};
