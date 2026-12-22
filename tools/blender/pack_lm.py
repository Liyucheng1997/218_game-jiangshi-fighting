"""把 level.py 烘焙出的浮点光照贴图 / AO 压成 webp，并拷贝符箓、匾额贴图到 public/textures。"""
import json, os
import numpy as np
from PIL import Image
from scipy import ndimage as nd

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SRC = os.path.join(ROOT, '.captures', 'blender')
MD, TX = os.path.join(ROOT, 'public', 'models'), os.path.join(ROOT, 'public', 'textures')
S = 2.2
P = np.load(os.path.join(SRC, 'lm.npy')).astype(np.float32)
P = np.stack([nd.gaussian_filter(P[..., i], .7) for i in range(3)], -1)
x = np.clip(P / S, 0, 1)
x = np.where(x <= .0031308, x * 12.92, 1.055 * np.power(np.maximum(x, 1e-6), 1 / 2.4) - .055)
Image.fromarray((np.flipud(x) * 255 + .5).astype(np.uint8)).save(os.path.join(MD, 'level_light.webp'), quality=86, method=6)
A = np.load(os.path.join(SRC, 'ao.npy')).astype(np.float32)
A = np.clip(nd.gaussian_filter(A, .6), 0, 1)
a = (np.flipud(A) * 255).astype(np.uint8)
Image.fromarray(np.stack([a] * 3, -1)).save(os.path.join(MD, 'level_ao.webp'), quality=82, method=6)
j = json.load(open(os.path.join(MD, 'level.json')))
j['lmScale'] = S
json.dump(j, open(os.path.join(MD, 'level.json'), 'w'))
for n in ('fu1', 'pl_yizhuang', 'pl_luoxia', 'pl_l1', 'pl_l2'):
    Image.open(os.path.join(ROOT, 'tools', 'blender', 'tex', n + '.png')).convert('RGB').save(os.path.join(TX, n + '.webp'), quality=88)
for f in ('level_light.webp', 'level_ao.webp'):
    print(f, os.path.getsize(os.path.join(MD, f)) // 1024, 'KB')
