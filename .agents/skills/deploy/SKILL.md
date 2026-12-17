---
name: deploy
description: How to put Streets of Prague online, on the Cloudflare beta (beta.streetsofprague.com; no longer mbxp) and on production at Cloudflare (play.streetsofprague.com), which script to run in which situation, in what order, and what to check afterwards. Use when the user asks to deploy, ship, publish, release, cut a version, update the beta or production, upload new map data, or roll back a bad deploy or a bad map.
---

# Deploying Streets of Prague

Two sites, four scripts. Production only runs released versions; everything else goes
to the beta. The background (the release tag, the map data version, the
map format and why they are separate) is in `docs/versioning.md`; read it before
changing a script or when something below doesn't fit the situation.

| Site | Address | Script | Map it serves |
|---|---|---|---|
| Beta | <https://beta.streetsofprague.com> (Cloudflare, since 8 November 2026) | `scripts/deploy-cloudflare-beta.sh` | the local `public/data`, uploaded to R2 as `beta-<id>` (or production's, when identical) |
| Beta on mbxp | (not where the address points now) | `scripts/deploy-mbxp.sh` | the local `public/data` |
| Production | <https://play.streetsofprague.com> (Cloudflare) | `scripts/release.sh` (which runs `scripts/deploy-cloudflare.sh`) | the R2 version named in `deploy/data-version` |

Production's Worker answers at `play.streetsofprague.com` and at `streetsofprague.com`,
where the game used to be. `GAME_MOVED` in `deploy/address` says which is the game
(`yes` since 8 October 2026): with `yes`, pages at `streetsofprague.com` are redirected to `play.` (`/api` and the
game's files still answer at both, for tabs left open) and the beta posts its forms to
`play.`; empty, the game is at `streetsofprague.com`. Changing it moves the game
for every player: only when the user asks, and `GAME_MOVED=` plus a patch release takes
it back.

The earlier `streets-beta.jonasjancarik.cz` address remains a working alias of the beta.
`streets.jonasjancarik.cz` permanently redirects to the game through a Cloudflare
Redirect Rule on `jonasjancarik.cz`, preserving paths and query strings. Use
`play.streetsofprague.com` in links and deployment reports once the game is there.

Deploy only what the user asked for. "Deploy to beta" doesn't include production.
"Deploy to prod" always means a release, since production takes nothing else: if the
user didn't say which kind, ask whether it is a patch (fixes), minor (new things) or
major one.

## Before any deploy

1. `git status`: every script refuses uncommitted changes. Commit first (small logical
   commits; see the user's git rules).
2. Did the change touch what the pipeline writes or how the game reads it? Then see
   "The map changed" below before deploying.
3. Production deploys need main pushed for a release (`release.sh` checks it), and a
   working `cf` login (`cf auth whoami`; the token expires).

## Which script

**Beta only** (the usual quick check of new code):

    scripts/deploy-cloudflare-beta.sh

It builds the current commit and deploys it as the Worker `streets-of-prague-beta`
(the files, and `worker/beta.js` for those it doesn't have), with the local map uploaded to R2 under its fingerprint
(`beta-<id>`). When the local map is file for file the one in `deploy/data-version`
(after `upload-data.sh`), it uses that one by name instead. An unchanged map isn't sent again; a changed one is a whole new upload
(about 1.4 GB, some minutes), and an interrupted one is finished by running it again.
`--dry-run` uploads and builds but deploys nothing and never prunes maps.

**Notes for the beta.** The beta calls itself the test version: its start screen links to
the regular game and lists what's different, from `deploy/beta-notes.json`. Before each
beta deploy, run `node scripts/beta-notes.mjs` (the deploy scripts run it too, and only
warn). It prints the commits since the last release. Rewrite them as a few short lines
for players, in `en` and `cs`, about what they'll see or feel in the game, not how it was
built ("Helicopters fly over Prague, and you can land on roofs", not "Add helicopter
system"). Leave out fixes nobody would notice. Set `"after"` to the latest release tag
the script names, commit the file, then deploy. Notes written after an older release, or
a beta that is the release itself, show no list, only the link to the regular game, so a
release needs no clean-up.

`scripts/deploy-mbxp.sh` deploys to mbxp as before, but beta.streetsofprague.com is a
Worker custom domain now and doesn't reach it; the handbook's "Deploying" says how to
point the address back.

**Beta, then production** (the usual order when both are wanted): deploy the beta, check
it (below), then release. The beta uses the local map and
production the uploaded one, so a beta that works says the code is fine, not that the
uploaded map is the same as the local one.

**Production:**

Every production release must have written, player-facing release notes comparing
it with the previous production release. Identify that release first; review both
`git log <previous>..HEAD` and `git diff <previous>...HEAD`. Summarize the final
features, noticeable fixes and limitations, excluding reverted changes. Name the
previous release and link to the full comparison. An automatically generated commit
list is not a substitute for written notes.

Save the reviewed notes in `docs/releases/vX.Y.Z.md`, commit them with the release
preparation, and pass the file explicitly. Write and review the notes before tagging
or publishing; use the Claude writing oracle when the standing writing instructions
apply. `release.sh` refuses missing or empty notes and requires the
`<previous>...<new>` comparison in them.

    scripts/release.sh patch --notes-file docs/releases/vX.Y.Z.md

`patch`, `minor` or `major` counts up from the latest release (after `v0.2.3`: `v0.2.4`,
`v0.3.0`, `v1.0.0`); an exact number such as `v0.2.0` works too. Main must be pushed. It
typechecks and checks the map on R2 first, then tags, pushes the tag, publishes the
GitHub release and runs the Cloudflare deploy. `--no-deploy` stops after the release.
If the script fails before "git tag", nothing was published and it can simply be run
again after the fix. If it fails after the tag (the deploy itself), the release exists:
fix the cause and run `scripts/deploy-cloudflare.sh` on the same commit, don't release
again.

`scripts/deploy-cloudflare.sh` on its own refuses a commit that isn't a release tag. It
is for that retry and for rollbacks. `--untagged` makes it deploy any commit: only when
the user asks for exactly that, in an emergency.

## The map changed

Only needed when the map in `public/data` should reach production. The beta takes the
local map with every deploy, so it needs none of this.

1. Check the local map is whole and readable: `node scripts/check-data-format.mjs public/data`.
2. Upload it under a new name, the date plus a suffix if needed:
   `scripts/upload-data.sh 2026-10-05`. It needs the rclone remote `streets:` (handbook,
   "After rebuilding map data"). It takes a while: about 0.7 GB in tens of thousands of
   files. Interrupted? Run it again with `--resume`.
3. Commit `deploy/data-version` and `deploy/data-history`, which the script updated,
   push, and release.
4. If the code now needs this map (the format number rose, or it relies on a file or
   field older maps lack), set `deploy/data-oldest` to the new version in the same
   commit. `node scripts/check-data-versions.mjs` checks the three files agree.

Never reuse or try to fix up a version name. Retained maps have per-folder locks;
a corrected map gets a new name. Successful deploys automatically keep the current
and previous distinct map for each site and remove older maps. The helper serializes
uploads and deployments, and preserves one staged production upload. See
`docs/versioning.md`, "Keeping old maps", for inspection, cleanup and recovery.

If the change altered the files' layout so that older code can't read the new map (or
the new code the old map), raise `FORMAT` in `pipeline/layers.py` and `DATA_FORMAT` in
`src/data.ts` together in one commit, rebuild, then do the steps above. Until the
new map is uploaded the production deploy refuses to run, which is the point.

`public/data` is shared by parallel sessions (and worktrees), so before uploading make
sure nobody is rebuilding it: a map uploaded mid-rebuild is a mix that can't be fixed
under the same name.

## What to check afterwards

Both scripts print the HTTP status of the page and of the map index on mbxp, or the
deployment from `cf` on Cloudflare. Then:

- Open the site and wait for the map to load. A format mismatch or a missing map shows
  as "Something went wrong: …" on the loading screen.
- `curl https://play.streetsofprague.com/version.json` should show the new game and map.
- Open the settings panel and read the last line: `Version … · date · map data …`. It
  should name the commit or tag just deployed. On production the map is the version in
  `deploy/data-version`; on the beta it is the day the map was built.
- For anything about how the game plays, use the scene-testing skill before deploying,
  not the live site.

Tell the user what was deployed where (commit or tag, and the map), and what was
checked.

## Rolling back

- **Production, bad code:** check out the previous tag and run
  `scripts/deploy-cloudflare.sh`. The tag carries its own `deploy/data-version` and that
  map must still be retained (`node scripts/map-retention.mjs plan`). Tags whose
  scripts predate retention should use the Cloudflare dashboard rollback instead,
  followed by reconciling retention state. Checking out a tag changes the branch state, so ask the user
  first, and go back to main afterwards.
- **Production, bad map:** revert the commit that changed `deploy/data-version`, push,
  and release that as a patch. Nothing is uploaded or deleted.
- **Cloudflare beta:** roll back to a Worker version using either retained beta map;
  reconcile `_retention/state.json` with the live sites before the next deployment.
- **Old mbxp beta:** each release's map id is on the server in
  `/home/jonas/deployments/streets-of-prague/releases/<commit>/data-id`, and the live
  one in `current-data`. From the earlier commit, run
  `DATA_ID=<id> scripts/deploy-mbxp.sh` to deploy it with the map it had.

## The newsletter signup and the feedback form

Production's Worker (`worker/index.js`) answers `/api/subscribe` and `/api/feedback`,
for the beta too. Its settings are in `deploy/newsletter`, `deploy/feedback` and one
two secrets; the player-forms skill has the setup steps and what to do when a form
doesn't work. After a release that
changed any of it, check that
`curl -s -X POST https://play.streetsofprague.com/api/subscribe -H 'Origin: https://play.streetsofprague.com' -H 'Content-Type: application/json' -d '{"email":"nobody"}'`
answers `{"error":"email"}` (the Worker is there and set up) and not `unavailable` (the
secret or the numbers are missing); the same with `/api/feedback` and `'{"message":""}'`
answers `{"error":"message"}`. A real signup or message sends an email, so do that only
with the user's own address.

## The anonymous statistics

Production's Worker also takes the game's anonymous statistics at `/api/report`
(`worker/stats.js`; what is sent and how to read it is in `docs/telemetry.md`). The beta's
come here too. After a release that changed `src/telemetry.ts` or `worker/stats.js`, check
that
`curl -s -o /dev/null -w '%{http_code}' -X POST https://play.streetsofprague.com/api/report -H 'Origin: https://play.streetsofprague.com' -d '{"e":"nope"}'`
answers `400` (the Worker is there and has its dataset; `503` means the `TELEMETRY`
binding is missing, `404` or the game's page that the Worker isn't taking the address).
That request stores nothing. Then open the site, start a game, and after a few minutes
`node scripts/telemetry-dashboard.mjs` should show it; filter by the new version.

`scripts/deploy-cloudflare.sh --dry-run` builds and validates any commit and deploys
nothing: use it to check a change to the Worker's settings before releasing.
`scripts/local-two-hosts.sh` runs the Worker locally as both of its addresses, and
`node scripts/check-two-hosts.mjs` checks what each answers; use them after changing
which requests the Worker takes or what the old address does.

## Things that go wrong

- **The game stays on "Loading…" for one player right after a deploy.** Their browser asked
  for a new file before every Cloudflare location had it. Both Workers answer a missing
  file with `no-store` (`worker/assets.js`, checked by `node scripts/check-worker-404.mjs`),
  so a reload fixes it. Before 17 December 2026 that 404 was kept for a year, and a
  browser that got one needs its cache cleared.
- **"This map lacks what the live map has."** `scripts/check-map-against-live.mjs`
  (in the beta deploy and `upload-data.sh`) compares Prague's map with the one production
  serves: index flags, the files in `praha_now/` and the fields of a sample of tiles. A
  build step ran without one of its inputs and the map has a whole kind of data missing
  (in December 2026: the paid-parking zones, with no `public/data/praha_parking.json` in a
  worktree, and the trees' canopy, with a `tree_sizes.py` layer made by older code). The
  assembly says the same as `WARNING:` lines at its end. Rebuild that layer; to deploy
  without it on purpose, `MAP_CHECK_ACCEPT="why"`.
- **"This commit is not a release."** Production was asked to take an untagged commit:
  release it instead, or deploy it to the beta.
- **"Commit your changes first."** The tree is dirty, often `deploy/data-version` after
  an upload.
- **The format check fails on production.** The code reads a format the uploaded map
  doesn't have: upload the map (above), don't lower the number.
- **`cf deploy` fails with "You need to enable Analytics Engine".** A one-time switch for
  the account, in the dashboard under Workers, Analytics Engine (done on 1 October 2026).
  The dry run doesn't catch it; the upload does, after the release is already tagged.
- **`cf deploy` fails on authentication.** `cf auth whoami`, then let the user log in
  again; the account id is set in the script.
- **mbxp is unreachable.** The script tries `mbxp-remote`; if that fails too, see the
  mbxp-server-management skill.
- **Map files load slowly or the data address changed.** The addresses the bucket
  answers at, the Cache Rule each needs and how to check caching are in
  `docs/versioning.md`, "Where the map is served".
- **Old maps pile up on mbxp** in `data/`. They share unchanged files, so they cost
  little; removing them is the user's decision.
