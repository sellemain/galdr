# Run Galdr with Docker

The Galdr image is an optional runtime for people and agents that do not want to install Python, ffmpeg, and the scientific Python stack on the host. The normal contributor workflow remains `uv sync`.

Release images are published at [`ghcr.io/sellemain/galdr`](https://github.com/sellemain/galdr/pkgs/container/galdr) and can be pulled anonymously. Each image is built from the repository's committed `uv.lock`, so Galdr, yt-dlp, and the Python analysis stack use the same exact dependency versions exercised by CI. Pull a newer Galdr image when you want newer locked dependencies.

## Workspace storage

Galdr keeps durable data in a bind-mounted workspace:

```text
work/
├── audio/       # supplied or downloaded source media
├── analysis/    # generated analysis artifacts
└── .galdr/      # cross-track catalog state
```

Runtime caches live at `/cache`. They are disposable and may be backed by a Docker volume for faster repeated runs. Never rely on the container writable layer for source media or analysis artifacts.

## Analyze a local file

From a directory containing `audio/song.mp3`:

```bash
docker run --rm \
  --user "$(id -u):$(id -g)" \
  -v "$PWD:/work" \
  ghcr.io/sellemain/galdr:latest \
  listen audio/song.mp3 --name song
```

The result is written to `analysis/song/`. A successful analysis includes `galdr-complete.json`. Its absence means the run stopped or failed before all requested modules completed; inspect or regenerate the directory rather than treating it as complete.

Each run writes into a hidden sibling staging directory before promotion to `analysis/<slug>/`. A cancelled container may leave a hidden `.slug.tmp-*` directory; incomplete staged output is not promoted. A failure before promotion leaves the previous completed directory intact. For an existing result, promotion renames that directory to a backup, then renames staging into place. Readers may briefly find the canonical path absent between renames. On ordinary promotion failure Galdr attempts to restore the backup, but interruption or failed restoration can leave the canonical path absent; promotion is not crash-durable.

On a successful rerun, only an existing regular `context.json` is carried forward as opaque bytes. This keeps fetched lyrics, source metadata, and frame descriptions even if the JSON is currently malformed; a missing context stays missing. Old generated reports, plots, streams, indexes, and completion markers are replaced, not copied. A symlink, directory, or other non-regular `context.json`, or a failed context copy, aborts promotion and leaves the previous track directory unchanged.

## Fetch and analyze

```bash
docker run --rm \
  --user "$(id -u):$(id -g)" \
  -v "$PWD:/work" \
  -v galdr-cache:/cache \
  ghcr.io/sellemain/galdr:latest \
  fetch '<youtube-url>' --analyze
```

Local analysis and prompt assembly do not need network access. Fetch, optional frame downloads/descriptions, Inner Ear uploads, and dependency updates can use it; see [SECURITY.md](../SECURITY.md) for the data sent and limits.

## Separate mounts for workers

```bash
docker run --rm \
  --user 1000:1000 \
  -v /srv/galdr/audio:/work/audio:ro \
  -v /srv/galdr/analysis:/work/analysis \
  -v galdr-catalog:/work/.galdr \
  -v galdr-cache:/cache \
  ghcr.io/sellemain/galdr:latest \
  listen audio/song.flac --name song
```

Use one writer per `analysis/<slug>` and catalog. Galdr does not currently coordinate concurrent writes to the same track or catalog file.

## Paths and permissions

The container sets these defaults:

- `GALDR_AUDIO_DIR=/work/audio`
- `GALDR_ANALYSIS_DIR=/work/analysis`
- `GALDR_CATALOG_DIR=/work/.galdr`
- `XDG_CACHE_HOME=/cache`

CLI flags override the defaults. On Linux, `--user "$(id -u):$(id -g)"` keeps generated files owned by the invoking user. The image itself runs as an unprivileged user when `--user` is omitted.

## Upgrades and diagnostics

Run `doctor` to inspect the image runtime:

```bash
docker run --rm ghcr.io/sellemain/galdr:latest doctor
```

Pull a newer image to update Galdr or yt-dlp. Do not use `galdr update-deps` as an image-upgrade mechanism; changes inside a disposable container are lost.

Release tags are immutable. Prefer a version tag or `sha-<commit>` tag in automation rather than `latest`.
