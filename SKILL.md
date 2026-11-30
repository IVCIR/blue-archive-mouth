---
name: blue-archive-mouth
description: Extract a Blue Archive SD GLB's exact mouth atlas and reconstruct its authored mouth timing from GLB metadata or local Unity AssetBundles. Use for 蔚蓝档案 GLB 嘴型、嘴部图集、动画事件, atlas mismatch diagnosis, or viewer-ready mouth events.
---

# Blue Archive Mouth Extraction

1. Run [scripts/extract_mouth.py](scripts/extract_mouth.py) on the supplied GLB. The script reads only its JSON chunk and identifies the character, EyeMouth material, and clips. If a matching local AssetBundle directory is available, pass `--bundle-dir` and use a Python environment with UnityPy and Pillow. With the GLB alone, the script uses embedded BAAD animation events and reports which evidence is missing.

   ```powershell
   python scripts/extract_mouth.py 'D:/path/to/CHxxxx.glb' --out 'D:/path/to/CHxxxx-mouth'
   python scripts/extract_mouth.py 'D:/path/to/CHxxxx.glb' --bundle-dir 'D:/path/to/AssetBundles' --out 'D:/path/to/CHxxxx-mouth'
   ```

   On the BAAD Windows workspace, check `D:/BAAD/baad/.venv/Scripts/python.exe` for UnityPy. The local JP PC bundles have been at `D:/sundry/opencdr/BlueArchive_JP/BlueArchive_Data/StreamingAssets/AssetBundles`. Confirm the GLB and bundles are from the same release or distinguish the source versions in the result. Use `--character` or `--material` when the GLB contains multiple candidates, and `--material-bundle` when candidate bundles bind different atlases.

2. Read `mouth-analysis.json`. Report the atlas name and reference, the number of matched clips and events, unresolved clips or dependencies, and the path to any exported PNG. With a resolved 8×8 atlas, `mouth-events.json` is compatible with the BAAD viewer and lives beside the `textures/` directory. Keep a model's output together so the relative atlas path resolves.

3. Verify one changing clip against its raw event sequence and one frame that uses the default atlas cell. Distinguish authored mouth changes from voice lip-sync and visual fit. A GLB can contain baked mouth pixels or TRS-only animation and still lack sources for either the full atlas or timing.

For reference resolution, event encoding, legacy mouth geometry or a failed extraction, read [references/asset-evidence.md](references/asset-evidence.md).
