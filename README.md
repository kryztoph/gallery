# Amazon Gallery Export

Local-only Apple Photos export tooling for a curated family gallery.

## Setup

```sh
./.venv/bin/python --version
```

The project uses a local `.venv` and no third-party dependencies.

## Curate In Apple Photos

Create an Apple Photos album named exactly:

```text
Amazon Gallery
```

Add the photos and videos you want to stage for Amazon Photos.

You can create the empty album from the CLI:

```sh
./.venv/bin/python amazon_gallery_export.py --create-album
```

If macOS prompts for Automation or Photos access, approve it and re-run the command. If Photos is slow to respond, open Photos manually and create the album there.

## Dry Run

```sh
./.venv/bin/python amazon_gallery_export.py --dry-run
```

This checks the album and prints counts without exporting media.

## Populate Album With All Photos

To add every Apple Photos library item to the staging album once:

```sh
./.venv/bin/python amazon_gallery_export.py --populate-all
```

This changes only album membership in Apple Photos. It does not copy files or upload anything.

## Export

```sh
./.venv/bin/python amazon_gallery_export.py
```

Default output:

```text
~/Pictures/Amazon Photos Staging/Amazon Gallery/<YYYY-MM-DD-HHMMSS>/
  edited/
  originals/
  manifest.csv
  export-summary.txt
```

The exporter writes local files only. It does not upload anything to Amazon Photos.

## Options

```sh
./.venv/bin/python amazon_gallery_export.py --help
```
