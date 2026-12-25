# V2 — real rigged human characters
The first procedural animation proved the renderer works, but its primitive-shaped faces and static staging were unacceptable. This branch tests a reusable **actual 3D character factory** before attempting the full story again.

- Blender 4.5.17 LTS, Cycles CPU.
- MPFB 2.0.18, exact extension archive SHA-256 pinned.
- Official CC0 MakeHuman system assets and Faceunits 01: real humanoid meshes with eyes, textured skin, fitted hair/clothes, skeletal deformation and expression shape keys. No illustrative image planes, external video footage, or audio.
- Characters: Anaya, Kabir and Nani. Their different ages, body shapes, wardrobe, hair and skin are defined in `v2/characters.py`. A 6-second vertical test shows individual close-ups and simple animated expressions. This is a quality gate, not the completed 30-second story.
- `v2/character_preview.py` implements the same script CLI as `render.py`, so future stories can call the factory. Subsequent full-story work should use the persistent rigged characters, authored pose/animation blocks and richer environments.
- Workflow: open/update PR to start the V2 character quality test, download its artifact, inspect faces and motion. Do not claim reference-quality results until the output is actually reviewed.

Asset license: [MPFB license](https://github.com/makehumancommunity/mpfb2/blob/v2.0.18/LICENSE.md) and [MakeHuman CC0 asset packs](https://static.makehumancommunity.org/assets/assetpacks.html). The addon code is installed separately under GPL; bundled graphical assets are CC0.
