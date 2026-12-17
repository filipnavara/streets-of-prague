# Versions of the game and the map

read_when: cutting a release; uploading or rebuilding map data; changing the files the
pipeline writes or how the game reads them; changing a deploy script; rolling back; cleaning R2 maps.

Which script to run in which situation, step by step: `.agents/skills/deploy/SKILL.md`.

## The three numbers

**The game's version** is a git tag on `main` (`v1.2.3`), published as a GitHub release.
`vite.config.js` reads `git describe`, so a build made from the tag is `v1.2.3` and one
made five commits later is `v1.2.3-5-gabc1234`.

**The map data version** is the name of a folder in the R2 bucket
`streets-of-prague-data`, such as `2026-10-01-b2` (the date, then a letter and number if
there was more than one that day). It is chosen when the map is uploaded.
`deploy/data-version` holds the name of the version in use and is committed, so every
commit, and so every tag, names the map it goes with. There is no separate number
covering both: the tag is that number.

**The map format** is a whole number saying how the map's files are laid out. `FORMAT`
in `pipeline/layers.py` writes it into each area's `index.json`, and `DATA_FORMAT` in
`src/data.ts` is the one the game reads. The game checks it before reading anything else
and stops with a message if the two differ. A map with no number was built before the
number existed and counts as 1.

The game changes many times a day and the map rarely, which is why they are versioned
apart: a release that changes only code keeps pointing at the map already uploaded.

## Which maps a commit can use

Two more files, committed with `deploy/data-version`, say which maps a commit works with:

- `deploy/data-history` lists every map version, oldest first, one per line. It is
  append-only: `scripts/upload-data.sh` adds the new version once the upload is
  verified. Version names don't sort in a way the scripts rely on (a second upload on
  one day is `-b2`), so this order is what "older" and "newer" mean.
- `deploy/data-oldest` is the oldest map version this code still plays correctly with.
  The commit works with every map from there to `deploy/data-version`.

Most commits leave `data-oldest` alone. Raise it, to the first map that works, in the
same commit as any code that can't do without newer map files: always when the format
number rises, and also when code starts relying on a map file or field that older maps
lack and has no fallback for.

`node scripts/check-data-versions.mjs` fails unless both names are in the history,
`data-oldest` is not later than `data-version`, and the map at `data-version` on R2 is in
the format the code reads (`--offline` skips that last check). With `--accepted` it
prints the compatible versions from `data-oldest` to `data-version`, one per line.
This records compatibility, not which historical maps are still stored. Both
`scripts/release.sh` and `scripts/deploy-cloudflare.sh` run it.

## What index.json records

Besides the map itself, each `<area>_now/index.json` has:

- `format`: the map format, above.
- `built`: when the pipeline last assembled the area (UTC).
- `pipeline`: the commit the pipeline was run from, with `-dirty` if files differed
  from it.

## version.json

Both deploy scripts write `version.json` at the site root with
`scripts/write-version-json.mjs`:

    { "game": "v1.2.3", "built": "2026-10-01", "map": "2026-10-01-b2", "mapFormat": 1,
      "mapsAccepted": ["2026-10-01-b2"] }

`game` is what `git describe` gave the build (as in the settings panel), `map` the map
it goes with and `mapsAccepted` the range from the check above. On the beta the map is
`beta-<id>`, or production's map when the local one is the same (on mbxp, the bare fingerprint id), and that is the only one accepted.
Cloudflare serves it with `Cache-Control: no-store` (the generated `_headers`); Caddy on
mbxp sends no such header, so the game asks for it with `cache: 'no-store'` instead.

An open tab reads it (`src/update.ts`) on load and when it becomes visible again, at
most every 15 minutes. If `game` differs from the tab's own version, the settings panel
and the start screen show "A newer version of the game is available" with a Reload
button. Failures are ignored; the game never reloads itself. The mobile app will read
the same file.

Caching on the web, checked 2026-10-02: `index.html` is `max-age=0, must-revalidate`,
files under `/assets/` are `max-age=31536000, immutable` (their names carry a hash), and
map files are `max-age=31536000, immutable`.

## When to raise the format

Raise `FORMAT` and `DATA_FORMAT` together, in one commit, whenever code from before the
change could not read the new files, or the new code could not read the old ones: a
changed binary layout, a renamed or removed field the game needs, a different tile grid
scheme. Adding a file or field that older code ignores and newer code treats as optional
does not need it.

After raising it, raise `deploy/data-oldest` too once the new map is uploaded (it is
the first map in the new format), then rebuild the map, upload it under a new version name and commit
`deploy/data-version` before deploying. The deploy scripts refuse to go on until the
map and the code agree.

`node scripts/check-data-format.mjs <folder or URL>` does that comparison by hand, for
`public/data` or for `https://data.streetsofprague.com/<version>/`. It also fails
if the two constants differ from each other.

## Uploading a map

    scripts/upload-data.sh 2026-10-05

It checks the local map's format, uploads `public/data` to R2 under that name, compares
checksums of every file, and writes the name to `deploy/data-version`. Commit that file.

A version is uploaded once and never changed. The script refuses a name that is already
on R2; `--resume` finishes an upload of the same files that was interrupted, and fails
if a file already there differs. The files are served with a one-year `immutable` cache
header, so a file that changed under the same name would reach some players and not
others: a corrected map always gets a new name. A production version recorded in
`deploy/data-history` cannot be uploaded again after pruning, including with `--resume`.

## Releasing

    scripts/release.sh patch --notes-file docs/releases/vX.Y.Z.md

Every production release needs written, player-facing release notes. Before writing
them, compare the proposed release with the previous production release using both
`git log <previous>..HEAD` and `git diff <previous>...HEAD`. Describe the changes that
remain in the final code, including new features, noticeable fixes and limitations;
do not describe reverted commits as shipped features. Include a link to the full
comparison and name the previous release. Save the reviewed notes in
`docs/releases/vX.Y.Z.md` and commit them with the release preparation.

The release command requires a nonempty `--notes-file` containing the comparison
`<previous>...<new>` before it creates a tag. An automatically generated commit list does not replace
written release notes.

`patch`, `minor` and `major` count up from the latest release (after `v0.2.3`:
`v0.2.4`, `v0.3.0`, `v1.0.0`); a number such as `v1.2.3` can be given instead. With
`main` committed and pushed, it typechecks, checks that the map named in
`deploy/data-version` is on R2 in the format the code reads, and only then tags the
commit, publishes the GitHub release using the written notes and map compatibility, and
runs `scripts/deploy-cloudflare.sh`. `--no-deploy` stops after the release.

The release notes say which maps it works with: "Needs map X or newer" when
`deploy/data-oldest` differs from the previous release's (a release from before the file
existed counts as different only if the map format changed), otherwise "Works with maps
from X". The list of releases is thereby the record of which updates needed a new map.

Production only runs released versions. `scripts/deploy-cloudflare.sh` refuses a commit
that isn't a release tag, so what is live always has a version number, a GitHub release
with notes and a named map, and the previous state to go back to is always the previous
tag. A fix that can't wait is a `patch` release. Code that isn't ready for a version
goes to the beta. For an emergency, `scripts/deploy-cloudflare.sh --untagged` deploys
the current commit anyway; the settings panel then shows something like
`v1.2.3-2-gabc1234`, and the next release puts things right.

## The two sites

**Production** (<https://play.streetsofprague.com>, or <https://streetsofprague.com>
while `GAME_MOVED` in `deploy/address` is empty; the same Worker answers at both) is built by
`scripts/deploy-cloudflare.sh` with the address of the map version baked into the code.
An open tab, a cached page and an earlier deployment each keep loading the map they were
built for.

**The beta** (<https://beta.streetsofprague.com>) has been on Cloudflare since 8 November
2026: `scripts/deploy-cloudflare-beta.sh` deploys any commit, no release needed, as the
Worker `streets-of-prague-beta` (the game's files, and `worker/beta.js` for the ones it
doesn't have). Its map is the local `public/data`,
uploaded to R2 as `beta-<id>`, where the id is a fingerprint of the files' paths, sizes
and modification times; there is no entry in `deploy/data-version`. A changed map gets a
new name, so open tabs keep the map they started with, and an unchanged one isn't sent
again. When the local map is file for file the one `deploy/data-version` names (it was
just uploaded for a release), the beta uses that map under its name instead of a second
copy, so both sites show the same map name. The forms and statistics go to production's Worker.

**mbxp**, where the beta used to be, is still built by `scripts/deploy-mbxp.sh` from the
local `public/data`, but beta.streetsofprague.com is a Worker custom domain now and
doesn't reach it (the handbook's "Deploying" says how to point it back).
Each map is kept on the server in `data/<id>` and served at `data/<id>/`, where the id is a fingerprint of the files' paths, sizes and modification
times. A changed map therefore gets a new folder and a new address: the game that is
running keeps its map until the new one is whole, and browsers never mix files of two
maps. Files that are unchanged are hard links to the previous map's, so only the
differences are sent and stored. On the server, `current` and `current-data` name the
live commit and map, and `releases/<commit>/data-id` the map each release went out with.
Old folders in `data/` are not removed automatically.

## What the settings panel shows

`Version v1.2.3 · 2026-10-01 · map data 2026-10-01-b2`: the game's version, the day it
was built, and the map. On production the map is the data version, on the beta
`beta-<id>` or, when it's the same map, production's data version. On mbxp and in local
runs it is the day the map was built (`built` in `index.json`), or `local` for a map
built before that was recorded.

## Rolling back

- **A bad release on Cloudflare.** Check out the previous tag and run
  `scripts/deploy-cloudflare.sh`. The tag brings its own `deploy/data-version`, and that
  map must be one of the retained maps listed by `node scripts/map-retention.mjs plan`.
  Older tags may need their map rebuilt and uploaded under a new name. Old tags
  whose deployment script predates retention should be rolled back through the
  Cloudflare dashboard instead; then reconcile retention state before deploying again.
- **A bad map on Cloudflare.** Revert the commit that changed `deploy/data-version` and
  release that as a patch. Nothing is uploaded or deleted.
- **The beta.** The current and previous distinct beta maps stay on R2. A Worker
  version using either map, rolled back in
  Cloudflare's dashboard (Workers, `streets-of-prague-beta`, Deployments) comes back with
  the map it was built for. Or check out the earlier commit with its map in
  `public/data` and run `scripts/deploy-cloudflare-beta.sh` again. After a dashboard
  rollback, reconcile retention state before deploying again.
- **mbxp.** Check out the earlier commit and run
  `DATA_ID=<id> scripts/deploy-mbxp.sh`, with the id from that release's `data-id` file,
  to deploy it with the map it had. Without `DATA_ID` it takes the local map.

## Where the map is served

The bucket answers at two addresses:

- `https://data.streetsofprague.com/<version>/`, which the deploy and release scripts
  use.
- `https://streets-data.jonasjancarik.cz/<version>/`, the earlier address. Releases up
  to v0.1.0 have it built into their code, so it stays connected to the bucket for as
  long as any of them might be deployed again.

Each address has a Cache Rule in its own Cloudflare zone: files are eligible for cache
and kept as long as their `Cache-Control` header says. Without the rule Cloudflare
caches the `.bin.gz` files but fetches every `.json` from R2 on each request. A new
address for the bucket needs its own rule. The `cf` login used for deploys can connect
a domain to the bucket but is not allowed to read or change Cache Rules; those are made
in the dashboard (the zone → Caching → Cache Rules) or with a token that has that
permission.

To check that an address caches, download a file twice and read `cf-cache-status` on
the second response; it should be `HIT`:

    curl -s -o /dev/null -D - https://data.streetsofprague.com/<version>/praha_now/index.json | grep -i cf-cache-status

Use a full download as above, not `curl -I`: a header-only request reports `DYNAMIC`
here even for a file that is cached.

## Keeping old maps

R2 keeps the current and previous distinct map for production and for beta: at most
four deployed maps, fewer when the sites share one. Code-only deployments do not
rotate the previous map. A rollback swaps the current and previous maps. Older
releases and browser tabs that still need a deleted map may no longer load it.

`scripts/map-retention.mjs` wraps both Cloudflare deployment scripts. After a
successful deployment it checks the live site's game and map against the build,
records the new current/previous maps in R2 at `_retention/state.json`, and deletes
older map folders with Cloudflare server-side prefix-delete jobs. Each job must
name the exact obsolete folder, including its trailing slash; bucket-wide deletion
is refused. The helper saves job IDs in the state record and waits for completion
or verifies directly through S3 that the folder is empty, since job status can lag
behind deletion. Failed or cancelled jobs stop cleanup. It reads both live sites before deleting and refuses cleanup if
either disagrees with that record. Failed deployments and dry runs do not prune.
Per-folder R2 locks protect the retained maps from deletion and overwriting;
other map versions still use new names and immutable uploads.

Uploads, beta dry runs, deployments and cleanup share an R2 mutex at
`_retention/deploy.lock`, acquired with an atomic conditional S3 write. This prevents
one deployment deleting another's upload. `scripts/upload-data.sh` records one staged
production map, which also survives unrelated beta deployments until it is deployed
or superseded by a newer explicit upload. A failed upload can leave that staged
entry; resume it before deploying. The normal steady state is at most four maps.
The helper needs `cf`, `rclone` with the existing `streets:` remote, and AWS CLI v2
with conditional PutObject support. It reads S3 credentials from that remote without
printing them or changing AWS configuration. On Windows it runs npm's `cf` script
with Node directly (a `cf.cmd` shim can't be started without a shell), and AWS CLI v2
must be on the `PATH` (winget installs it to `C:\Program Files\Amazon\AWSCLIV2`;
without it, taking the lock fails with "Could not acquire").

If cf's Node HTTP client cannot connect but curl can, run cleanup with
`R2_CF_TRANSPORT=curl`. This sends the same lock and job requests through curl,
using `CLOUDFLARE_API_TOKEN` or the existing default cf login (on macOS, or in `%APPDATA%\xdg.config` on Windows). The bearer
token is passed through stdin and is never written to a file or command argument.
An expired default login must be refreshed with cf first. Normal deployments use
the cf CLI unless this fallback is selected in their environment.

For a large initial backlog, set `R2_CLEANUP_WORKERS=4` to run up to four
independent prefix-deletion jobs together. Ordinary cleanup uses one worker.
All workers finish or stop before the shared mutex is released.

Inspect or retry cleanup without redeploying the game:

    node scripts/map-retention.mjs plan
    node scripts/map-retention.mjs cleanup

The first command only reads. The second uses the saved current/previous maps,
verifies their indexes directly through S3, sets and checks their lock rules, then
removes obsolete folders. It stops on missing maps, unknown folders, unexpected
lock rules or live-site mismatches. An interrupted cleanup can be run again; saved job IDs are polled rather than
resubmitted. If a job-creation response was lost before its ID was saved, inspect
`cf r2 buckets jobs list --bucket-name streets-of-prague-data --job-type prefixDelete`
and reconcile that job before retrying. Job creation is never automatically retried.

The one-time migration from indefinite retention is:

    node scripts/map-retention.mjs init <previous-prod-map> <previous-beta-map>
    node scripts/map-retention.mjs init <previous-prod-map> <previous-beta-map> --apply

Choose the previous distinct maps from historical deployments' `version.json`, not
folder names or upload times. The first command previews the exact folders; `--apply`
replaces the old blanket lock with per-map locks, saves the state and cleans up.
Do not initialize an existing retention record again.

If a process dies with the mutex held, first confirm no upload, deployment or cleanup
is running on any machine. Inspect the owner with
`rclone cat streets:streets-of-prague-data/_retention/deploy.lock`; only then remove
that exact key with `rclone deletefile` and rerun the interrupted command. The lock
has no automatic timeout because map uploads can take a long time. If a deployment
went live before its state was saved, or someone rolled back through the dashboard,
read both live `version.json` files and reconcile the saved current/previous maps
before retrying; do not bypass the mismatch check.
