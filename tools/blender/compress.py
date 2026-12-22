"""对烘焙好的角色 / 枪 / 手 glb 做 Draco 网格压缩（贴图原样保留）。
用法：blender -b -P tools/blender/compress.py -- char_normal ...   （默认处理 build/raw 下全部）
原始文件移到 .captures/raw/，压缩结果写回 public/models/。"""
import bpy, os, sys, glob, shutil
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
MD, RAW = os.path.join(ROOT, 'public', 'models'), os.path.join(ROOT, '.captures', 'raw')
os.makedirs(RAW, exist_ok=True)
names = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else [os.path.basename(p)[:-4] for p in glob.glob(MD + '/*.glb') if 'level' not in p]
for n in names:
    dst, raw = os.path.join(MD, n + '.glb'), os.path.join(RAW, n + '.glb')
    if b'KHR_draco' in open(dst, 'rb').read(200000):
        if not os.path.exists(raw):
            continue
    else:
        shutil.copyfile(dst, raw)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=raw, bone_heuristic='BLENDER', merge_vertices=False)
    for o in list(bpy.data.objects):
        if o.name.startswith('Icosphere'):
            bpy.data.objects.remove(o)
    bpy.ops.export_scene.gltf(filepath=dst, export_format='GLB', export_image_format='AUTO', export_yup=True, export_animations=False, export_attributes=True, export_extras=True,
                              export_vertex_color='NONE', export_skins=True, export_draco_mesh_compression_enable=True, export_draco_mesh_compression_level=7,
                              export_draco_position_quantization=14, export_draco_normal_quantization=10, export_draco_texcoord_quantization=13, export_draco_color_quantization=8, export_draco_generic_quantization=12)
    print(f'[draco] {n} {os.path.getsize(raw) // 1024} -> {os.path.getsize(dst) // 1024} KB', flush=True)
