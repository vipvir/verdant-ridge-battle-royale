# Verdant Ridge Archipelago — Original Battle Royale Map Pack

**Verdant Ridge Archipelago** is an original `2048m × 2048m` Battle Royale island map inspired by tropical/green-hill Battle Royale pacing (elevated central peaks, valley towns, river-crossing choke points, coastal cliffs, and outer islands), redesigned from scratch with original geography, road networks, POIs, heightmaps, procedural PBR textures, and modular 3D assets for **Unity**, **Unreal Engine 5**, and **Godot 4**.

---

## Key Geographic & Gameplay Changes (Original Design)
- **Crescent Mainland + Emerald Bay + 2 Outer Islands**: An asymmetric mainland indented by Emerald Bay (SE), paired with **Port Coral** (SW harbor island with a sandbar spit & suspension-style stone bridge) and **Beacon Crag** (NE lighthouse islet).
- **Serpent River & Hydro Reservoir**: A diagonal winding river flows from an elevated **+14m mountain lake** behind **Hydro Dam** (NW gorge) down through the central valley into Emerald Bay, crossed by **3 strategic river bridges** (North Gorge, Central Valley, South Delta).
- **10 Original POIs**:
  1. **Summit Citadel** (`High`, elev ~62m) — Central-north hilltop fortress & observatory
  2. **Skyline Airfield** (`High`, elev ~21m) — NE plateau airstrip with 2 arched hangars, control tower & fuel depot
  3. **Hydro Dam** (`Medium-High`, elev ~18m) — NW concrete dam & turbine hall
  4. **Timber Mill** (`Medium`, elev ~18m) — West valley sawmill & stacked lumber cover
  5. **Verdant Hollow** (`High`, elev ~20m) — South-central residential battle town & plaza
  6. **Port Coral** (`High`, elev ~9.5m) — SW dock island with containers, warehouses, crane & pier
  7. **Ironworks Refinery** (`Medium-High`, elev ~16m) — South industrial plant & 4 storage silos
  8. **Terrace Farms** (`Medium`, elev ~30m) — East stepped agricultural slopes & barns
  9. **Cliffside Ruins** (`Medium`, elev ~48m) — West headland stone abbey & bell tower
  10. **Beacon Crag** (`Medium-High`, elev ~22m) — NE lighthouse & coastal outpost

---

## Directory Structure

| Path | Description |
| :--- | :--- |
| `heightmaps/terrain_heightmap_1025_16bit.r16` | `1025×1025` 16-bit little-endian raw heightmap (Unity / Unreal native) |
| `heightmaps/terrain_heightmap_1025_16bit.png` | `1025×1025` 16-bit grayscale PNG heightmap (Godot / Blender / Unreal) |
| `heightmaps/terrain_heightmap_1024_8bit.png` | `1024×1024` 8-bit compatibility/preview heightmap |
| `textures/terrain_albedo_2048.png` | `2048×2048` PBR terrain albedo (sand, grass, cliffs, farm rows, roads, runway) |
| `textures/terrain_normal_2048.png` | `2048×2048` tangent-space terrain normal map |
| `textures/terrain_splatmap_rgba_1024.png` | `1024×1024` RGBA weight map (`R`=Grass, `G`=Rock, `B`=Sand, `A`=Road) |
| `textures/buildings_atlas_1024.png` | `1024×1024` 4×4 tiled PBR texture atlas for buildings, bridges, foliage & props |
| `textures/minimap_tactical_2048.png` | `2048×2048` tactical minimap with `A1–H8` grid, bridges & POI labels |
| `models/verdant_ridge_full_map.glb` | Self-contained binary glTF 2.0 full scene (embedded textures, named nodes) |
| `models/verdant_ridge_full_map.obj` | Grouped Wavefront OBJ + `.mtl` |
| `models/prefabs/*.glb` | 12 standalone origin-centered modular `.glb` prefabs |
| `config/map_metadata.json` | Exact world bounds, sea/reservoir levels, POI & bridge coordinates |
| `previews/` | Shaded top-down and 3D perspective preview renders |
| `tools/` | Reproducible C + Python map generator (`terrain_gen.c`, `build_map.py`) |

---

## World Scale & Coordinate Reference
- **World Size**: `2048m × 2048m` (`X, Z ∈ [-1024, +1024]`)
- **Elevation Range**: `-18.0m` to `+120.0m` (**Total Height Span = `138.0m`**)
- **Ocean Sea Level**: `Y = 0.0m` (corresponding to `18.0m` above `-18.0m` floor)
- **Upper Reservoir Water Level**: `Y = 14.0m`

---

## Engine Import Guides

### 1. Unity (URP / HDRP / Built-in)
- **Quick 3D Scene Import**: Drag `models/verdant_ridge_full_map.glb` (Unity `com.unity.glTFast` or `models/verdant_ridge_full_map.obj`) into `Assets/`. Every POI, bridge, tree, and water plane appears as a separate child GameObject.
- **Native Unity Terrain**:
  1. Create a **Terrain**, open *Terrain Settings* → set **Terrain Width = 2048**, **Terrain Length = 2048**, **Terrain Height = 138**, and **Heightmap Resolution = 1025 × 1025**.
  2. Click **Import Raw…**, select `heightmaps/terrain_heightmap_1025_16bit.r16` (**Bit 16**, **Windows / Little Endian**, **1025 × 1025**).
  3. Position the Terrain at `(-1024, -18, -1024)` so Ocean Sea Level sits cleanly at `Y = 0`.
  4. Apply `textures/terrain_albedo_2048.png` & `textures/terrain_normal_2048.png` or import `textures/terrain_splatmap_rgba_1024.png` into your 4 Terrain Layers (`Grass`, `Rock`, `Sand`, `Road`).
  5. Place a `2048×2048` water plane at `Y = 0` and reservoir plane at `(-485, 14, -475)`.

### 2. Unreal Engine 5
1. Switch to **Landscape Mode** → **Import from File**.
2. Select `heightmaps/terrain_heightmap_1025_16bit.r16` (or `.png`).
3. Set Landscape Scale: `X = 200.0`, `Y = 200.0` (for `2048m` across 1024 quads), `Z = 26.953` (`138m / 512m * 100` in UE's ±256 scale) — verify Z height span equals `13800 cm` (`138m`).
4. Import `textures/terrain_splatmap_rgba_1024.png` channels (`R, G, B, A`) as Landscape Weight Layers (`Grass`, `Rock`, `Sand`, `Road`) or assign `terrain_albedo_2048.png` + `terrain_normal_2048.png` directly to a Landscape Material.
5. Drag `models/verdant_ridge_full_map.glb` or `models/prefabs/*.glb` into the Content Browser (enable UE's built-in **glTF Importer** plugin).

### 3. Godot 4
1. Copy `models/verdant_ridge_full_map.glb` (and `models/prefabs/*.glb`) into your Godot `res://` project folder.
2. Double-click `verdant_ridge_full_map.glb` → **New Inherited Scene** — all embedded PBR textures (`TerrainMat`, `StructuresAtlasMat`, `OceanWaterMat`, `ReservoirWaterMat`) and named POI nodes load automatically!
3. Add collision shapes via **Mesh → Create Trimesh Static Body** on `Terrain`, `Bridges`, and `POI_*` nodes (or use `heightmaps/terrain_heightmap_1025_16bit.png` with `HeightMapShape3D` / `Terrain3D`).
4. Use `textures/minimap_tactical_2048.png` directly in a `TextureRect` for your in-game tactical map UI!
