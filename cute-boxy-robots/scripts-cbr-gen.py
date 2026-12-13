#!/usr/bin/python3.14
# Génère une série de cartes "cute boxy robot" sur le ComfyUI2 de bob (Qwen-Image + Lightning 4-steps)
# Usage: cbr-gen.py <prefix> "<mood>" "<background>" [seed]
import json, struct, sys, time, urllib.request, urllib.parse, subprocess

SSH = ["ssh", "-i", "/home/clawd/.ssh/id_ed25519_bob", "azel@192.168.1.53"]
SHARE = "/home/azel/smolBSD/share/cbr"   # côté bob
MNT = "/mnt/cbr"                          # côté VM (même dossier en 9p)
COMFY = "http://127.0.0.1:8188"           # vu depuis bob
W, H = 1696, 448

BASE = {
 "60": {"inputs": {"filename_prefix": "cbr", "images": ["75:8", 0]}, "class_type": "SaveImage"},
 "75:58": {"inputs": {"width": W, "height": H, "batch_size": 1}, "class_type": "EmptySD3LatentImage"},
 "75:7": {"inputs": {"text": "", "clip": ["75:38", 0]}, "class_type": "CLIPTextEncode"},
 "75:66": {"inputs": {"shift": 3.1, "model": ["75:73", 0]}, "class_type": "ModelSamplingAuraFlow"},
 "75:8": {"inputs": {"samples": ["75:3", 0], "vae": ["75:39", 0]}, "class_type": "VAEDecode"},
 "75:37": {"inputs": {"unet_name": "qwen_image_fp8_e4m3fn.safetensors", "weight_dtype": "default"}, "class_type": "UNETLoader"},
 "75:6": {"inputs": {"text": "", "clip": ["75:38", 0]}, "class_type": "CLIPTextEncode"},
 "75:38": {"inputs": {"clip_name": "qwen_2.5_vl_7b_fp8_scaled.safetensors", "type": "qwen_image", "device": "default"}, "class_type": "CLIPLoader"},
 "75:39": {"inputs": {"vae_name": "qwen_image_vae.safetensors"}, "class_type": "VAELoader"},
 "75:3": {"inputs": {"seed": 0, "steps": 4, "cfg": 1.0, "sampler_name": "euler", "scheduler": "simple", "denoise": 1.0,
          "model": ["75:66", 0], "positive": ["75:6", 0], "negative": ["75:7", 0], "latent_image": ["75:58", 0]}, "class_type": "KSampler"},
 "75:73": {"inputs": {"lora_name": "Qwen/Qwen-Image-Lightning-4steps-V1.0.safetensors", "strength_model": 1.0, "model": ["75:37", 0]}, "class_type": "LoraLoaderModelOnly"},
}

STYLE = ("flat vector cartoon style, thick black outlines, humorous comic book illustration, "
         "smooth {bg} gradient background, head and shoulders centered, no text, no speech bubble, no letters, no watermark")
TEMPLATE = ("A comic book close-up portrait of a cute boxy robot with a square cream-white head, "
            "black screen face with two round glowing cyan eyes, {mood}, ")

def ssh_run(cmd):
    return subprocess.run(SSH + [cmd], capture_output=True, text=True, timeout=120)

def main():
    prefix, mood, bg = sys.argv[1], sys.argv[2], sys.argv[3]
    seed = int(sys.argv[4]) if len(sys.argv) > 4 else 42
    wf = json.loads(json.dumps(BASE))
    wf["60"]["inputs"]["filename_prefix"] = prefix
    wf["75:6"]["inputs"]["text"] = TEMPLATE.format(mood=mood) + STYLE.format(bg=bg)
    wf["75:3"]["inputs"]["seed"] = seed
    with open(MNT + "/" + prefix + ".json", "w") as f:
        json.dump({"prompt": wf, "client_id": "pico-cbr"}, f)
    r = ssh_run("curl -s -X POST " + COMFY + "/prompt -H 'Content-Type: application/json' -d @" + SHARE + "/" + prefix + ".json")
    out = json.loads(r.stdout)
    if "prompt_id" not in out:
        print("SUBMIT FAIL:", r.stdout[:400]); sys.exit(1)
    pid = out["prompt_id"]
    # polling
    for _ in range(60):  # jusqu'à 5 min
        time.sleep(5)
        h = ssh_run("curl -s " + COMFY + "/history/" + pid)
        try:
            d = json.loads(h.stdout)
        except Exception:
            continue
        if pid in d:
            st = d[pid].get("status", {})
            if st.get("status_str") == "error":
                print("GEN ERROR:", json.dumps(d[pid].get("status", {}))[:300]); sys.exit(1)
            if "60" not in d[pid].get("outputs", {}):
                continue
            fn = d[pid]["outputs"]["60"]["images"][0]["filename"]
            r2 = ssh_run("curl -s '" + COMFY + "/view?filename=" + fn + "&type=output' -o " + SHARE + "/" + prefix + ".png")
            print("OK file=" + prefix + ".png comfy=" + fn)
            return
    print("TIMEOUT waiting history"); sys.exit(1)

main()
