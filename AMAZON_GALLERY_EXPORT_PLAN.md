# Amazon Gallery Local Export Plan

## Summary

Build a semi-automated local export workflow for a curated Apple Photos album named `Amazon Gallery`. The workflow creates a reviewable intermediate folder on this Mac only, with no Amazon upload and no network dependency.

Default output:

```text
~/Pictures/Amazon Photos Staging/Amazon Gallery/<YYYY-MM-DD-HHMMSS>/
  edited/
  originals/
  manifest.csv
  export-summary.txt
```

Use Apple Photos as the source of truth: curate people/pets/family photos manually into the `Amazon Gallery` album, then run the exporter.

## Implementation

- Use a Python CLI as the local orchestration layer.
- Use `osascript`/AppleScript for the Photos-specific actions.
- Use a project-local `.venv` for Python isolation. The v1 implementation uses only the Python standard library and installs no dependencies.
- Export every item from the Photos album named exactly `Amazon Gallery`.
- Export the visible edited/current version into `edited/`.
- Export the original asset into `originals/`.
- Include both photos and videos.
- Preserve embedded metadata as provided by Apple Photos export.
- Use stable, date-first filenames where available, falling back to the asset index/original filename when date data is unavailable.
- Generate `manifest.csv` and `export-summary.txt`.
- Support a dry-run mode before exporting files.

## Behavior And Failure Handling

- If the `Amazon Gallery` album is missing, stop with a clear message.
- If the album is empty, stop without creating a full export.
- If an individual asset fails to export, continue with the rest and record the failure in `manifest.csv` and `export-summary.txt`.
- If Photos permission prompts appear, grant local Photos access manually and re-run.
- Live Photos are handled as Apple Photos exposes them during export: still image plus paired video when Photos provides both, otherwise the available file.
- Do not directly read or write inside `~/Pictures/Photos Library.photoslibrary`.
- Do not upload to Amazon Photos in v1.
- Each real run creates a fresh timestamped export folder. Existing exports are never overwritten.

## Test Plan

- Dry run with missing `Amazon Gallery` album: verify clear failure and no export folder.
- Dry run with a small test album: verify counts are reported and no media files are written.
- Real export with a small mixed album:
  - one edited photo
  - one unedited photo
  - one video
  - one Live Photo if available
- Verify output folders contain edited and original exports.
- Verify `manifest.csv` rows match exported items.
- Verify `export-summary.txt` totals match the manifest.
- Re-run export and confirm a new timestamped folder is created without modifying the prior export.

## Assumptions And Defaults

- Source album name is exactly `Amazon Gallery`.
- Staging root is `~/Pictures/Amazon Photos Staging/Amazon Gallery`.
- v1 is local-only: no Amazon Photos upload, browser automation, or cloud sync.
- Photos and videos are both included.
- Both edited/current versions and originals are exported.
- Fresh timestamped export folders are preferred over incremental in-place updates.
- No dependency installation is required for v1.
