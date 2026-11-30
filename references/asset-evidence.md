# Asset Evidence

## Texture identity and placement

- Read the matching Unity `Material.m_SavedProperties.m_TexEnvs` entry for `_MouthTileTex`. Resolve its PPtr using the material's serialized-file external reference (CAB) and the 64-bit PathID. Preserve the file's saved texture scale, color space and the material's `_MouthTint` in the report. An identical 8×8 layout is insufficient to prove texture identity.
- CH0339 and CH0340 in the checked JP PC release both reference `Character_Mouth` (CAB `cab-ca4647707fbc5f385b4b732947de9c75`, PathID `6943113984227578831`). `Character_Mouth_Decagramaton` is a different, grey atlas. The two materials use neutral white `_MouthTint`. A shared bundle from an older date can still be the dependency of a newer material. Search for the referenced CAB, including older bundle copies.
- The checked `MX/C-EyesMouth` shader uses the main texture for eyes and samples the mouth atlas using `uv * _MouthTileTex_ST.xy + _MouthTileTex_ST.zw` on the mouth region. The game uses bottom-origin UVs; exported PNG rows start at the top. For an already-split mouth primitive, retain its UVs and apply the atlas transform against the Unity UV convention. If a legacy model has one EyeMouth primitive, verify that the intended mouth island falls within Unity UV `u <= 0.25, v <= 0.25` for this shader version before splitting. Preserve the source indices, vertex attributes, skin weights and bind matrices. Use the host viewer's existing split or GLB-baking utility only when the user requests geometry edits.

## Timeline evidence

- A BAAD GLB can retain the Unity event list at `scenes[scene].extras.BAAD_unity_animation.clips[].events`. Raw `AnimationClip.m_Events` is the bundle-level source. `m_FloatCurves` and glTF TRS or weight channels can be intact without any mouth events.
- Match the complete exported track or the clip name and unsigned hexadecimal PathID. Unity PathIDs can be negative and exceed JavaScript's safe integer range. A display name match without identifier evidence is provisional, especially when more than one source clip has the name. Validate event times against the exported clip duration.
- In the checked client, `CharacterMouthEventReceiver.ConvertTileIndexToUV` splits the nonnegative code into `rowBottom, column = divmod(abs(code), 100)`. An 8×8 PNG's top-origin zero-based tile is `(7 - rowBottom) * 8 + column`. Preserve the explicit flip event or negative-code flip and the `SetMouthTileToDefault` reset. Use the matching prefab's `MouthDefaultUV` when present. Avoid using a baked GLB mouth, the material's saved offset or another character's default as a substitute for the prefab reset.
- Use piecewise-constant events at action-local timestamps. Re-evaluate when seeking, looping or changing clip. Authored events are separate from voice-driven lip-sync. The checked client's `SpineLipsyncExcel` / `LipsyncDataRepository` refers to Spine; a connection to a given SD character's 3D rendering requires evidence.

## When the files are incomplete

- With no matching atlas CAB, deliver the recoverable timeline plus the unresolved CAB and PathID. A baked base-color image is useful for viewing that one mouth only.
- With no embedded or matched raw events, report the number of inspected clips and any event-bearing clips available in the source that have no matching GLB track. Keep an empty event array when the source is available and the clip has no mouth events. Treat arbitrary preview rhythms as previews.
- If a new client uses another event packing or atlas grid, verify the material and receiver first. The bundled helper emits BAAD viewer sidecars for the verified 8×8 convention.
