"""Extract authored Blue Archive mouth events and a material-bound atlas."""

from __future__ import annotations

import argparse
import json
import math
import re
import struct
from pathlib import Path


CHARACTER = re.compile(r"(?<![A-Za-z0-9])CH\d{4}(?!\d)", re.IGNORECASE)
MOUTH_FUNCTIONS = {"SetMouthTile", "SetHorizontallyFlippedMouthTile", "SetMouthTileToDefault"}
GRID = (8, 8)


def read_glb(path: Path) -> dict:
    with path.open("rb") as file:
        magic, version, size = struct.unpack("<4sII", file.read(12))
        length, kind = struct.unpack("<I4s", file.read(8))
        if (magic, version, kind) != (b"glTF", 2, b"JSON") or length > size - 20:
            raise ValueError("Expected a glTF 2.0 binary file with a JSON chunk")
        return json.loads(file.read(length))


def identify(model: Path, gltf: dict, character: str | None, material: str | None) -> tuple[str, str]:
    materials = {
        re.sub(r"_Mouth$", "", item.get("name", ""), flags=re.IGNORECASE)
        for item in gltf.get("materials", [])
        if re.search(r"_EyeMouth(?:_Mouth)?$", item.get("name", ""), re.IGNORECASE)
    }
    ids = {
        match.group().upper()
        for name in ([material] if material else materials)
        for match in CHARACTER.finditer(name)
    }
    if not ids:
        match = CHARACTER.search(model.stem)
        if match:
            ids.add(match.group().upper())
    if character:
        character = character.upper()
        if not CHARACTER.fullmatch(character):
            raise ValueError("--character must be a character ID such as CH0339")
    elif len(ids) == 1:
        character = ids.pop()
    else:
        raise ValueError(f"Specify --character. Detected IDs: {sorted(ids)}")
    if material is None:
        matches = [name for name in materials if name.upper().startswith(character + "_")]
        if len(matches) > 1:
            raise ValueError(f"Specify --material. Detected EyeMouth materials: {sorted(matches)}")
        material = matches[0] if matches else f"{character}_EyeMouth"
    return character, material


def animation_index(gltf: dict) -> dict:
    accessors = gltf.get("accessors", [])
    result = {}
    for clip in gltf.get("animations", []):
        name = clip.get("name")
        if not name:
            continue
        if name in result:
            raise ValueError(f"Duplicate GLB animation name: {name}")
        maxima = [accessors[sampler["input"]].get("max") for sampler in clip["samplers"]]
        result[name] = max((value[0] for value in maxima if value), default=None)
    return result


def decode(events: list, grid: tuple[int, int]) -> list:
    cols, rows = grid
    result = []
    for time, function, code in events:
        if not math.isfinite(time) or time < 0:
            raise ValueError(f"Invalid mouth event time {time}")
        if function == "SetMouthTileToDefault":
            result.append([time, None, False])
            continue
        row, col = divmod(abs(code), 100)
        if row >= rows or col >= cols:
            raise ValueError(f"Mouth code {code} is outside the {cols}×{rows} atlas")
        result.append([time, (rows - 1 - row) * cols + col, code < 0 or function.startswith("SetHorizontally")])
    return sorted(result, key=lambda event: event[0])


def bundle_has_cab(path: Path, cab: str) -> bool:
    from UnityPy.helpers.CompressionHelper import decompress_lz4, decompress_lzma

    with path.open("rb") as file:
        header = file.read(160)
        if not header.startswith(b"UnityFS\0"):
            return False
        version = struct.unpack_from(">I", header, 8)[0]
        offset = header.index(0, header.index(0, 12) + 1) + 1
        _, compressed, raw_size, flags = struct.unpack_from(">QIII", header, offset)
        if compressed > path.stat().st_size:
            return False
        start = offset + 20
        if version >= 7:
            start = (start + 15) & ~15
        if flags & 128:
            file.seek(-compressed, 2)
        else:
            file.seek(start)
        data = file.read(compressed)
    method = flags & 63
    if method in (2, 3):
        data = decompress_lz4(data, raw_size)
    elif method == 1:
        data = decompress_lzma(data)
    elif method != 0:
        return False
    return cab.encode() + b"\0" in data.lower()


def load_source(directory: Path, character: str, material_name: str, material_bundle: Path | None,
                output: Path, notes: list) -> tuple[dict, dict | None, list]:
    import UnityPy

    bundles = sorted(directory.glob("*.bundle"), key=lambda item: item.name)
    own = [path for path in bundles if character in {m.group().upper() for m in CHARACTER.finditer(path.name)}]
    if material_bundle and material_bundle not in own:
        own.append(material_bundle)
    bindings = {}
    raw_clips = {}
    defaults = []
    for path in own:
        filename = path.name.lower()
        if path != material_bundle and not any(term in filename for term in ("animationclips", "timelines", "materials", "_mxload-prefabs")):
            continue
        for obj in UnityPy.load(str(path)).objects:
            if obj.type.name == "AnimationClip":
                clip = obj.read()
                track = f"{clip.m_Name}--{obj.path_id & ((1 << 64) - 1):x}"
                events = [(e.time, e.functionName, e.intParameter) for e in clip.m_Events
                          if e.functionName in MOUTH_FUNCTIONS]
                if events:
                    raw_clips.setdefault(track, []).append((path.name, events))
            elif obj.type.name == "Material" and (not material_bundle or path == material_bundle):
                material = obj.read()
                if material.m_Name.casefold() != material_name.casefold():
                    continue
                slot = next((v for name, v in material.m_SavedProperties.m_TexEnvs if name == "_MouthTileTex"), None)
                if slot is None or not slot.m_Texture.m_PathID:
                    continue
                ptr = slot.m_Texture
                cab = (obj.assets_file.externals[ptr.m_FileID - 1].path.rsplit("/", 1)[-1]
                       if ptr.m_FileID else obj.assets_file.name)
                props = dict(material.m_SavedProperties.m_Floats)
                grid = (int(props.get("_MouthTileCols", 0)), int(props.get("_MouthTileRows", 0)))
                color = dict(material.m_SavedProperties.m_Colors).get("_MouthTint")
                tint = (color.r, color.g, color.b, color.a) if color is not None else None
                key = (cab.lower(), ptr.m_PathID, slot.m_Scale.x, slot.m_Scale.y, grid, tint)
                bindings.setdefault(key, []).append(path.name)
            elif obj.type.name == "MonoBehaviour" and "_mxload-prefabs" in filename:
                try:
                    receiver = obj.read()
                    if receiver.m_Script.read().m_ClassName != "CharacterMouthEventReceiver":
                        continue
                    uv = obj.read_typetree().get("MouthDefaultUV")
                    if uv:
                        defaults.append((receiver.m_GameObject.read().m_Name, uv))
                except (FileNotFoundError, ValueError, KeyError):
                    continue

    if len(bindings) != 1:
        count = len(bindings)
        candidates = sorted({path for sources in bindings.values() for path in sources})
        notes.append(f"Found {count} distinct _MouthTileTex bindings for {material_name}. "
                     f"Material bundle candidates: {candidates or 'none'}.")
        return raw_clips, None, defaults

    (cab, path_id, sx, sy, grid, tint), sources = next(iter(bindings.items()))
    atlas = {"cab": cab, "pathId": str(path_id), "materialBundles": sources,
             "grid": grid, "scale": [sx, sy], "tint": tint}
    candidates = [*own, *[path for path in bundles if path not in own and "common" in path.name.lower()]]
    selected = set(candidates)
    for path in candidates + [path for path in bundles if path not in selected]:
        try:
            has_cab = bundle_has_cab(path, cab)
        except (OSError, ValueError, RuntimeError, struct.error):
            continue
        if not has_cab:
            continue
        for obj in UnityPy.load(str(path)).objects:
            if obj.path_id != path_id or obj.type.name != "Texture2D" or obj.assets_file.name.lower() != cab:
                continue
            texture = obj.read()
            filename = f"textures/mouth-atlas-{path_id & ((1 << 64) - 1):x}.png"
            png = output / filename
            png.parent.mkdir(exist_ok=True)
            try:
                texture.image.save(png, format="PNG")
            except (OSError, ValueError) as error:
                notes.append(f"Could not decode {cab}:{path_id} from {path.name}: {error}")
                continue
            atlas.update(file=filename, name=texture.m_Name, srgb=int(texture.m_ColorSpace) == 1,
                         size=[texture.m_Width, texture.m_Height], textureBundle=path.name)
            return raw_clips, atlas, defaults
    notes.append(f"Referenced atlas {cab}:{path_id} was unavailable in {directory}.")
    return raw_clips, atlas, defaults


def inspect(model: Path, output: Path, bundle_dir: Path | None,
            material_bundle: Path | None, character_id: str | None, material_name: str | None) -> None:
    gltf = read_glb(model)
    character, material = identify(model, gltf, character_id, material_name)
    tracks = animation_index(gltf)
    scenes = gltf.get("scenes") or [{}]
    scene = scenes[gltf.get("scene", 0)]
    roots = scene.get("nodes", [])
    root_name = gltf["nodes"][roots[0]].get("name", "") if roots else ""
    embedded = scene.get("extras", {}).get("BAAD_unity_animation", {}).get("clips", [])
    embedded_events = {
        clip["track"]: [(e["time"], e["function"], e.get("int", 0)) for e in clip.get("events", [])
                        if e["function"] in MOUTH_FUNCTIONS]
        for clip in embedded if "track" in clip
    }
    output.mkdir(parents=True, exist_ok=True)
    if any((output / name).exists() for name in ("mouth-analysis.json", "mouth-events.json")):
        raise ValueError("Choose a fresh output directory to avoid mixing extraction results")

    notes = []
    raw, atlas, default_uvs = {}, None, []
    if bundle_dir:
        if not bundle_dir.is_dir():
            raise ValueError(f"AssetBundle directory does not exist: {bundle_dir}")
        raw, atlas, default_uvs = load_source(bundle_dir, character, material, material_bundle, output, notes)
    else:
        notes.append("GLB-only mode. The exact atlas and prefab default require matching AssetBundles.")
    grid = atlas["grid"] if atlas and all(atlas["grid"]) else GRID
    if not atlas or not all(atlas["grid"]):
        notes.append("Tile indices in the report use the checked 8×8 convention pending material confirmation.")
    default_tile = None
    selected_defaults = [uv for name, uv in default_uvs if name == root_name] or [uv for _, uv in default_uvs]
    unique_uvs = {(uv["x"], uv["y"]) for uv in selected_defaults}
    if len(unique_uvs) == 1:
        x, y = next(iter(unique_uvs))
        col, row = round(x * grid[0]), round(y * grid[1])
        on_grid = abs(x * grid[0] - col) < 0.0001 and abs(y * grid[1] - row) < 0.0001
        if on_grid and 0 <= x and 0 <= col < grid[0] and 0 <= row < grid[1]:
            default_tile = (grid[1] - 1 - row) * grid[0] + col
    if default_tile is None and bundle_dir:
        notes.append("No unambiguous, unflipped prefab default on the atlas grid.")
    clips = {}
    evidence = {}
    for track, duration in tracks.items():
        candidates = raw.get(track, [])
        distinct = {tuple(events) for _, events in candidates}
        if track in embedded_events:
            events, source = embedded_events[track], "GLB BAAD_unity_animation"
            if candidates and not any(
                len(version) == len(events)
                and all(abs(a[0] - b[0]) < 0.00001 and a[1:] == b[1:] for a, b in zip(version, events))
                for _, version in candidates
            ):
                notes.append(f"{track}: bundle and embedded events disagree. Used this GLB's embedded events.")
        elif len(distinct) == 1:
            events, source = candidates[0][1], candidates[0][0]
        elif len(distinct) > 1:
            notes.append(f"Conflicting source bundles for {track}. No event sequence selected.")
            continue
        else:
            continue
        try:
            timeline = decode(events, grid)
            if timeline and duration is not None and timeline[-1][0] > duration + 0.001:
                raise ValueError(f"last mouth event exceeds duration {duration:g} s")
        except ValueError as error:
            notes.append(f"{track}: {error}")
            continue
        clips[track] = timeline
        evidence[track] = {"source": source, "duration": duration, "rawEvents": events}

    report = {
        "model": str(model), "character": character, "material": material,
        "atlas": atlas, "defaultTile": default_tile, "defaultUvCandidates": default_uvs,
        "glbClipCount": len(tracks), "matchedClips": clips, "evidence": evidence,
        "sourceOnlyTracks": sorted(raw.keys() - tracks.keys()),
        "unmatchedGlbTracks": sorted(tracks.keys() - clips.keys()), "notes": notes,
    }
    if atlas and "file" in atlas and atlas["grid"] == GRID and all(size % 8 == 0 for size in atlas["size"]):
        sidecar = {"version": 1, "atlas": atlas, "scale": atlas["scale"],
                   "defaultTile": default_tile, "clips": {name: events for name, events in clips.items() if events}}
        (output / "mouth-events.json").write_text(json.dumps(sidecar, indent=2) + "\n", encoding="utf-8")
    (output / "mouth-analysis.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(f"{character}: {sum(map(len, clips.values()))} mouth events across "
          f"{sum(bool(events) for events in clips.values())}/{len(tracks)} GLB clips; "
          f"atlas: {atlas.get('name', 'unresolved') if atlas else 'unresolved'}")
    print(output / "mouth-analysis.json")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("glb", type=Path)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--bundle-dir", type=Path)
    parser.add_argument("--material-bundle", type=Path, help="Select a specific bundle for the matching EyeMouth material")
    parser.add_argument("--character")
    parser.add_argument("--material")
    args = parser.parse_args()
    if args.material_bundle and not args.bundle_dir:
        parser.error("--material-bundle requires --bundle-dir for dependency lookup")
    try:
        inspect(args.glb.resolve(), args.out.resolve(),
                args.bundle_dir.resolve() if args.bundle_dir else None,
                args.material_bundle.resolve() if args.material_bundle else None,
                args.character, args.material)
    except (ImportError, OSError, ValueError, KeyError, struct.error) as error:
        parser.exit(2, f"Extraction failed: {error}\n")


if __name__ == "__main__":
    main()
