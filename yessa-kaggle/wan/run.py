# YESSA Day 100 장면 3을 Wan 2.2 TI2V-5B(Apache 2.0)로 움직여 보는 시험. Kaggle 무료 GPU에서 실행.
import subprocess, sys, time, traceback
t0 = time.time()
def log(*a):
    print(f"[{time.time()-t0:7.1f}s]", *a, flush=True)
subprocess.run([sys.executable, "-m", "pip", "install", "-q", "-U", "diffusers>=0.35", "transformers", "accelerate",
                "ftfy", "sentencepiece", "imageio", "imageio-ffmpeg"], check=True)
import torch
from diffusers import WanImageToVideoPipeline, AutoencoderKLWan
from diffusers.utils import export_to_video, load_image
log("gpu", torch.cuda.get_device_name(0), "bf16", torch.cuda.is_bf16_supported())
URL = "https://raw.githubusercontent.com/jacobhong082-cmd/playlist-agent/yessa-scene-preview/day100v2_s3_react.jpg"
PROMPT = ("Three young Korean women in a dance practice room react in shock. The blonde woman in the middle grabs her head "
          "and gasps, the woman on the left shouts and points forward angrily, the woman on the right tilts her head, confused. "
          "Natural subtle body movement, realistic faces, handheld camera with slight shake, fluorescent light, K-drama look.")
NEG = ("distorted face, deformed hands, extra fingers, morphing, blurry, cartoon, oversaturated, static image, subtitles, "
       "watermark, text, low quality, jpeg artifacts")
MID = "Wan-AI/Wan2.2-TI2V-5B-Diffusers"
dt = torch.bfloat16 if torch.cuda.is_bf16_supported() else torch.float16
try:
    vae = AutoencoderKLWan.from_pretrained(MID, subfolder="vae", torch_dtype=torch.float32)
    pipe = WanImageToVideoPipeline.from_pretrained(MID, vae=vae, torch_dtype=dt)
    pipe.enable_model_cpu_offload()
    log("loaded", dt)
    img = load_image(URL).convert("RGB").resize((480, 832))
    img.save("/kaggle/working/input.jpg")
    for frames, steps in [(73, 30), (49, 25)]:
        try:
            out = pipe(image=img, prompt=PROMPT, negative_prompt=NEG, height=832, width=480,
                       num_frames=frames, num_inference_steps=steps, guidance_scale=5.0).frames[0]
            export_to_video(out, "/kaggle/working/wan_s3.mp4", fps=24)
            log("done", frames, "frames", steps, "steps")
            break
        except torch.cuda.OutOfMemoryError:
            log("OOM at", frames); torch.cuda.empty_cache()
except Exception:
    traceback.print_exc()
log("end")
