# Streets of Prague

- For every location under review, check Google Maps 3D, Street View or IPR Praha’s
  photo mesh against the game. Confirm what runs above and below each crossing.
  If imagery is unavailable, say so and keep the location marked unverified.
- For visual changes, check readability at normal top-down zoom and realism at pedestrian
  eye height. Concentrate extra model and animation detail in first and third person.
  Share it with the established overhead view when the improvement reads there and costs little.
  Blender MCP is available for model work. See [Art direction](docs/handbook.md#art-direction).
- `README.md` is the public front page: what the game is, how to run it, credits. Keep it
  short. How the game works, the URL options, the pipeline and deploying go in
  `docs/handbook.md` (formerly the README); credits stay in the README.
- `docs/evidence/` and `screenshots/` are local working records and aren't committed.
- Don't rebuild the whole map (terrain, targets or meshes) just to test a change: a full
  `praha` build takes over an hour. Rebuild only the tiles that answer the question, on a
  clone of a built map: `window.py` for terrain, `quick_meshes.py` for meshes (both in the
  terrain-steps skill, "The loop"). If neither fits, work out a smaller build that does,
  check it once against a full build's numbers and add it to the skill. Full builds are
  for a change that is going in.

- Beta is hosted on Cloudflare, not MBXP. Use `scripts/deploy-cloudflare-beta.sh` for <https://beta.streetsofprague.com>.
