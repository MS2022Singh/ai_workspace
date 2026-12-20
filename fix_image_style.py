from pathlib import Path
import ast, re

# ============================================================
# FIX: Rewrite BOTH image endpoints to always use style + seed
# ============================================================
mp = Path("main.py")
src = mp.read_text(encoding="utf-8")

# Find and replace /api/generate/image block
pat_gen = re.compile(r'@app\.post\("/api/generate/image"\)[\s\S]*?(?=\n@app\.)', re.MULTILINE)
new_gen = '''@app.post("/api/generate/image")
async def generate_image_endpoint(payload: UniversalPayload):
    """Generate an image via Pollinations; always honours style + a random seed."""
    import requests, base64, urllib.parse, time, random

    # Extract fields — accept multiple key names from the frontend
    prompt = payload.prompt or payload.query or payload.message or payload.get_text()
    style  = payload.style or "photorealistic"

    if not prompt or prompt == "(empty message)":
        prompt = "cosmic nebula galaxy"

    # Build the Pollinations prompt so style ACTUALLY changes output
    style_suffix = {
        "photorealistic": "photorealistic, 8k, highly detailed, photography",
        "anime / vector": "anime style, vector art, clean lines, studio ghibli inspired",
        "anime": "anime style, vector art, clean lines",
        "cyberpunk neon": "cyberpunk, neon glow, futuristic, high contrast",
        "oil painting": "oil painting style, visible brushstrokes, canvas texture, classical painting",
        "watercolor": "watercolor painting, soft bleeding colors, paper texture",
        "digital art": "digital art, concept art, highly detailed, artstation style",
        "pencil sketch": "pencil sketch, monochrome, hand drawn, shaded",
        "3d render": "3d render, blender, octane, subsurface scattering, studio lighting",
        "pixel art": "pixel art, 16-bit, retro game style",
        "comic book": "comic book style, bold ink lines, halftone shading",
        "fantasy art": "fantasy art, epic, detailed, magical atmosphere",
        "sci-fi space": "sci-fi, space, futuristic, cinematic",
        "steampunk": "steampunk, brass, gears, victorian industrial",
        "minimalist": "minimalist, clean, simple shapes, flat design",
        "vaporwave": "vaporwave, retro 80s, neon pink and cyan, sunset",
        "studio ghibli": "studio ghibli style, hand-drawn animation, warm colors",
        "low poly": "low poly, geometric, faceted, stylized 3d",
        "isometric": "isometric view, orthographic 3d, clean",
        "cinematic": "cinematic, dramatic lighting, film still, anamorphic",
        "concept art": "concept art, digital painting, detailed",
    }
    key = style.lower().strip()
    suffix = style_suffix.get(key, style)

    # Truly unique image every call:
    seed = random.randint(1, 2_000_000)

    full_prompt = f"{prompt}, {suffix}"
    encoded = urllib.parse.quote(full_prompt)
    url = f"https://image.pollinations.ai/prompt/{encoded}?width=1024&height=1024&nologo=true&seed={seed}&model=flux"

    try:
        r = requests.get(url, timeout=120)
        r.raise_for_status()
        b64 = base64.b64encode(r.content).decode("utf-8")
        data_uri = f"data:image/png;base64,{b64}"
        return {
            "status": "success",
            "prompt": prompt,
            "style": style,
            "seed": seed,
            "image": data_uri,
            "image_url": url,
            "response": f"Rendered \\u2018{prompt}\\u2019 in {style} style (seed {seed}).",
            "result": data_uri,
            "text": data_uri,
            "output": data_uri,
        }
    except Exception as e:
        return {"status": "error", "detail": str(e),
                "response": f"Image generation failed: {e}", "result": "error"}


'''

new_src, n1 = pat_gen.subn(lambda m: new_gen, src, count=1)
if n1 == 0:
    print("[1] WARNING: /api/generate/image endpoint not found")
else:
    print("[1] /api/generate/image replaced with style-aware version")

# Find and replace /api/image block
pat_img = re.compile(r'@app\.post\("/api/image"\)[\s\S]*?(?=\n@app\.|\Z)', re.MULTILINE)
new_img = '''@app.post("/api/image")
async def image_endpoint(payload: UniversalPayload):
    """Alias for /api/generate/image — ensures the frontend works either way."""
    return await generate_image_endpoint(payload)
'''
new_src, n2 = pat_img.subn(lambda m: new_img, new_src, count=1)
if n2 > 0:
    print("[2] /api/image now delegates to style-aware generator")
else:
    print("[2] SKIP: /api/image not present (only /api/generate/image exists)")

mp.write_text(new_src, encoding="utf-8")
ast.parse(new_src)
print("[3] main.py syntax OK")

# ============================================================
# FIX: Make the frontend always send style explicitly
# ============================================================
p = Path("ui/index.html")
html = p.read_text(encoding="utf-8")

# 1. Ensure the style <select> has id="imageStyle"
if 'id="imageStyle"' not in html:
    # Look for the dropdown that has Photorealistic as first option
    pat = re.compile(
        r'<select([^>]*)>(\s*<option[^>]*>\s*Photorealistic\s*</option>[\s\S]*?)</select>',
        re.IGNORECASE
    )
    def add_id(m):
        attrs = m.group(1)
        if 'id=' in attrs: return m.group(0)
        return '<select id="imageStyle"' + attrs + '>' + m.group(2) + '</select>'
    html2, changed = pat.subn(add_id, html, count=1)
    if changed > 0:
        html = html2
        print("[4] Added id=\"imageStyle\" to style dropdown")

# 2. Inject a global override that hijacks the image generation fetch
#    so style is ALWAYS sent, regardless of what the panel's own JS does.
hijack = '''<script id="ws-image-style-fix">
(function(){
  'use strict';
  var _fetch = window.fetch;
  window.fetch = function(url, opts) {
    var u = String(url || '');
    if (u.indexOf('/api/image') !== -1 || u.indexOf('/api/generate/image') !== -1) {
      var styleEl = document.getElementById('imageStyle')
                    || document.querySelector('#panel-image select');
      var style = styleEl ? styleEl.value : 'Photorealistic';

      // Find the prompt input in the image panel
      var promptEl = document.querySelector('#panel-image input[type="text"]')
                  || document.querySelector('#panel-image textarea');
      var prompt = promptEl ? promptEl.value : '';

      // Rebuild the body as JSON with style + prompt
      opts = opts || {};
      opts.method = 'POST';
      opts.headers = Object.assign({}, opts.headers || {}, {'Content-Type': 'application/json'});
      opts.body = JSON.stringify({
        prompt: prompt,
        query: prompt,
        message: prompt,
        style: style
      });
      console.log('[img-fix] sending style=' + style + ' prompt=' + prompt.substring(0,40));
    }
    return _fetch.call(this, url, opts);
  };
  console.log('[WS] Image style fix installed');
})();
</script>'''

if 'ws-image-style-fix' not in html:
    html = html.replace('</body>', hijack + '\n</body>', 1)
    print("[5] index.html: image style hijack installed")

p.write_text(html, encoding="utf-8")
print("[6] index.html saved, panels=" + str(html.count('id="panel-')))

print("\nDONE. Restart the server and hard-reload the browser.")
