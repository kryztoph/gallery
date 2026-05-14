#!/usr/bin/env python3
"""Export a curated Apple Photos album into a local Amazon Photos staging folder."""

from __future__ import annotations

import argparse
import csv
import re
import shutil
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Iterable


DEFAULT_ALBUM = "Amazon Gallery"
DEFAULT_OUTPUT_ROOT = Path("~/Pictures/Amazon Photos Staging/Amazon Gallery").expanduser()


LIST_ITEMS_APPLESCRIPT = r'''
on cleanText(valueText)
    set valueText to valueText as text
    set AppleScript's text item delimiters to linefeed
    set valueText to text items of valueText as text
    set AppleScript's text item delimiters to tab
    set valueText to text items of valueText as text
    set AppleScript's text item delimiters to ""
    return valueText
end cleanText

on twoDigits(valueNumber)
    set valueNumber to valueNumber as integer
    if valueNumber < 10 then
        return "0" & valueNumber
    end if
    return valueNumber as text
end twoDigits

on isoDate(valueDate)
    if valueDate is missing value then return ""
    set y to year of valueDate as integer
    set m to month of valueDate as integer
    set d to day of valueDate as integer
    set h to hours of valueDate as integer
    set minValue to minutes of valueDate as integer
    set s to seconds of valueDate as integer
    return (y as text) & "-" & twoDigits(m) & "-" & twoDigits(d) & " " & twoDigits(h) & ":" & twoDigits(minValue) & ":" & twoDigits(s)
end isoDate

on run argv
    set albumName to item 1 of argv
    set outputLines to {}
    with timeout of 600 seconds
        tell application "Photos"
            if not (exists album albumName) then
                error "Apple Photos album not found: " & albumName
            end if
            set targetAlbum to album albumName
            set albumItems to media items of targetAlbum
            repeat with itemIndex from 1 to count of albumItems
                set mediaItem to item itemIndex of albumItems
                set itemId to ""
                set itemFilename to ""
                set itemName to ""
                set itemDate to ""
                set itemKind to ""
                try
                    set itemId to id of mediaItem as text
                end try
                try
                    set itemFilename to filename of mediaItem as text
                end try
                try
                    set itemName to name of mediaItem as text
                end try
                try
                    set itemDate to my isoDate(date of mediaItem)
                end try
            try
                set itemKind to class of mediaItem as text
            end try
                set end of outputLines to (itemIndex as text) & tab & my cleanText(itemId) & tab & my cleanText(itemFilename) & tab & my cleanText(itemName) & tab & itemDate & tab & my cleanText(itemKind)
            end repeat
        end tell
    end timeout
    set AppleScript's text item delimiters to linefeed
    return outputLines as text
end run
'''


EXPORT_ITEM_APPLESCRIPT = r'''
on run argv
    set albumName to item 1 of argv
    set itemIndex to item 2 of argv as integer
    set exportMode to item 3 of argv
    set exportPath to item 4 of argv
    set exportFolder to POSIX file exportPath
    with timeout of 600 seconds
        tell application "Photos"
            if not (exists album albumName) then
                error "Apple Photos album not found: " & albumName
            end if
            set mediaItem to item itemIndex of media items of album albumName
            if exportMode is "original" then
                export {mediaItem} to exportFolder with using originals
            else
                export {mediaItem} to exportFolder without using originals
            end if
        end tell
    end timeout
end run
'''


CREATE_ALBUM_APPLESCRIPT = r'''
on run argv
    set albumName to item 1 of argv
    with timeout of 600 seconds
        tell application "Photos"
            if exists album albumName then
                return "exists"
            end if
            make new album named albumName
            return "created"
        end tell
    end timeout
end run
'''


POPULATE_ALBUM_APPLESCRIPT = r'''
on run argv
    set albumName to item 1 of argv
    with timeout of 3600 seconds
        tell application "Photos"
            if not (exists album albumName) then
                make new album named albumName
            end if
            set targetAlbum to album albumName
            set beforeCount to count of media items of targetAlbum
            set allItems to media items
            add allItems to targetAlbum
            set afterCount to count of media items of targetAlbum
            return (count of allItems as text) & tab & (beforeCount as text) & tab & (afterCount as text)
        end tell
    end timeout
end run
'''


@dataclass(frozen=True)
class PhotoItem:
    index: int
    asset_id: str
    original_filename: str
    name: str
    captured_at: str
    media_kind: str


@dataclass
class ExportResult:
    paths: list[Path]
    error: str = ""


def run_osascript(script: str, args: Iterable[str]) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["osascript", "-e", script, *args],
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        check=False,
    )


def clean_osascript_error(value: str) -> str:
    value = value.strip()
    return re.sub(r"^\d+:\d+:\s+execution error:\s+", "", value)


def osascript_error(result: subprocess.CompletedProcess[str]) -> str:
    return clean_osascript_error(result.stderr or result.stdout or "Unknown osascript failure")


def create_album(album: str) -> str:
    result = run_osascript(CREATE_ALBUM_APPLESCRIPT, [album])
    if result.returncode != 0:
        raise RuntimeError(osascript_error(result))
    return result.stdout.strip()


def populate_album_with_all_items(album: str) -> tuple[int, int, int]:
    result = run_osascript(POPULATE_ALBUM_APPLESCRIPT, [album])
    if result.returncode != 0:
        raise RuntimeError(osascript_error(result))
    parts = result.stdout.strip().split("\t")
    if len(parts) != 3:
        raise RuntimeError(f"Unexpected populate result: {result.stdout.strip()}")
    return int(parts[0]), int(parts[1]), int(parts[2])


def list_album_items(album: str) -> list[PhotoItem]:
    result = run_osascript(LIST_ITEMS_APPLESCRIPT, [album])
    if result.returncode != 0:
        raise RuntimeError(osascript_error(result))

    items: list[PhotoItem] = []
    for line in result.stdout.splitlines():
        if not line.strip():
            continue
        parts = line.split("\t")
        parts += [""] * (6 - len(parts))
        items.append(
            PhotoItem(
                index=int(parts[0]),
                asset_id=parts[1],
                original_filename=parts[2],
                name=parts[3],
                captured_at=parts[4],
                media_kind=parts[5],
            )
        )
    return items


def safe_filename_part(value: str, fallback: str) -> str:
    cleaned = "".join(ch if ch.isalnum() or ch in ("-", "_", ".") else "_" for ch in value.strip())
    cleaned = "_".join(part for part in cleaned.split("_") if part)
    return cleaned[:120] or fallback


def date_prefix(item: PhotoItem) -> str:
    if item.captured_at:
        return item.captured_at.replace("-", "").replace(":", "").replace(" ", "_")
    return "undated"


def base_name(item: PhotoItem) -> str:
    original_stem = Path(item.original_filename).stem if item.original_filename else ""
    preferred = original_stem or item.name or item.asset_id or f"item_{item.index:05d}"
    return f"{date_prefix(item)}_{item.index:05d}_{safe_filename_part(preferred, f'item_{item.index:05d}')}"


def unique_path(path: Path) -> Path:
    if not path.exists():
        return path
    stem = path.stem
    suffix = path.suffix
    for counter in range(2, 1000):
        candidate = path.with_name(f"{stem}_{counter}{suffix}")
        if not candidate.exists():
            return candidate
    raise RuntimeError(f"Could not create unique filename for {path}")


def files_in(path: Path) -> list[Path]:
    return sorted(file for file in path.iterdir() if file.is_file())


def inferred_media_kind(item: PhotoItem) -> str:
    suffix = Path(item.original_filename).suffix.lower()
    if suffix in {".jpg", ".jpeg", ".png", ".heic", ".heif", ".tif", ".tiff", ".gif", ".raw", ".dng"}:
        return "photo"
    if suffix in {".mov", ".mp4", ".m4v", ".avi", ".mts", ".m2ts", ".3gp"}:
        return "video"
    return "unknown"


def export_item(album: str, item: PhotoItem, mode: str, destination: Path) -> ExportResult:
    destination.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=f"amazon-gallery-{mode}-") as temp_dir:
        temp_path = Path(temp_dir)
        result = run_osascript(EXPORT_ITEM_APPLESCRIPT, [album, str(item.index), mode, str(temp_path)])
        if result.returncode != 0:
            return ExportResult(paths=[], error=osascript_error(result))

        exported_files = files_in(temp_path)
        if not exported_files:
            return ExportResult(paths=[], error=f"No files were exported for item {item.index}")

        moved_paths: list[Path] = []
        for file_number, exported_file in enumerate(exported_files, start=1):
            suffix = exported_file.suffix
            qualifier = mode
            if len(exported_files) > 1:
                qualifier = f"{mode}_{file_number:02d}"
            target = unique_path(destination / f"{base_name(item)}_{qualifier}{suffix}")
            shutil.move(str(exported_file), target)
            moved_paths.append(target)
        return ExportResult(paths=moved_paths)


def create_run_dir(output_root: Path) -> Path:
    timestamp = datetime.now().strftime("%Y-%m-%d-%H%M%S")
    run_dir = output_root / timestamp
    if run_dir.exists():
        run_dir = output_root / f"{timestamp}-{datetime.now().microsecond:06d}"
    run_dir.mkdir(parents=True, exist_ok=False)
    (run_dir / "edited").mkdir()
    (run_dir / "originals").mkdir()
    return run_dir


def write_manifest(path: Path, rows: list[dict[str, str]]) -> None:
    fieldnames = [
        "album",
        "index",
        "asset_id",
        "original_filename",
        "name",
        "captured_at",
        "media_kind",
        "edited_paths",
        "original_paths",
        "status",
        "error",
    ]
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def write_summary(path: Path, album: str, run_dir: Path, rows: list[dict[str, str]]) -> None:
    total = len(rows)
    completed = sum(1 for row in rows if row["status"] == "ok")
    failed = total - completed
    edited_count = sum(1 for row in rows if row["edited_paths"])
    original_count = sum(1 for row in rows if row["original_paths"])
    lines = [
        f"Album: {album}",
        f"Output: {run_dir}",
        f"Total items: {total}",
        f"Completed items: {completed}",
        f"Failed items: {failed}",
        f"Items with edited exports: {edited_count}",
        f"Items with original exports: {original_count}",
        "",
    ]
    if failed:
        lines.append("Failures:")
        for row in rows:
            if row["status"] != "ok":
                lines.append(f"- index {row['index']} {row['original_filename']}: {row['error']}")
    path.write_text("\n".join(lines), encoding="utf-8")


def print_dry_run(album: str, output_root: Path, items: list[PhotoItem]) -> None:
    photos = sum(1 for item in items if inferred_media_kind(item) == "photo")
    videos = sum(1 for item in items if inferred_media_kind(item) == "video")
    unknown = len(items) - photos - videos
    print(f"Album: {album}")
    print(f"Items found: {len(items)}")
    print(f"Photos: {photos}")
    print(f"Videos: {videos}")
    print(f"Other/unknown: {unknown}")
    print(f"Output root: {output_root}")
    if items:
        dates = sorted(item.captured_at for item in items if item.captured_at)
        if dates:
            print(f"Date range: {dates[0]} to {dates[-1]}")


def export_album(album: str, output_root: Path, items: list[PhotoItem]) -> int:
    if not items:
        print(f"Album '{album}' is empty. Nothing to export.")
        return 1

    run_dir = create_run_dir(output_root)
    edited_dir = run_dir / "edited"
    originals_dir = run_dir / "originals"
    rows: list[dict[str, str]] = []

    for item in items:
        print(f"Exporting {item.index}/{len(items)}: {item.original_filename or item.name or item.asset_id}")
        edited = export_item(album, item, "edited", edited_dir)
        original = export_item(album, item, "original", originals_dir)
        errors = [message for message in (edited.error, original.error) if message]
        rows.append(
            {
                "album": album,
                "index": str(item.index),
                "asset_id": item.asset_id,
                "original_filename": item.original_filename,
                "name": item.name,
                "captured_at": item.captured_at,
                "media_kind": item.media_kind,
                "edited_paths": ";".join(str(path) for path in edited.paths),
                "original_paths": ";".join(str(path) for path in original.paths),
                "status": "ok" if not errors else "error",
                "error": " | ".join(errors),
            }
        )

    write_manifest(run_dir / "manifest.csv", rows)
    write_summary(run_dir / "export-summary.txt", album, run_dir, rows)
    print(f"Export complete: {run_dir}")
    print(f"Failures: {sum(1 for row in rows if row['status'] != 'ok')}")
    return 0


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Export an Apple Photos album for Amazon Photos staging.")
    parser.add_argument("--album", default=DEFAULT_ALBUM, help=f"Apple Photos album name. Default: {DEFAULT_ALBUM!r}")
    parser.add_argument(
        "--output-root",
        type=Path,
        default=DEFAULT_OUTPUT_ROOT,
        help=f"Staging output root. Default: {DEFAULT_OUTPUT_ROOT}",
    )
    parser.add_argument("--dry-run", action="store_true", help="Inspect the album and print counts without exporting.")
    parser.add_argument("--create-album", action="store_true", help="Create the Photos album if it does not exist, then exit.")
    parser.add_argument(
        "--populate-all",
        action="store_true",
        help="Add every Apple Photos library item to the target album, then exit.",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    output_root = args.output_root.expanduser()

    if args.create_album:
        try:
            status = create_album(args.album)
        except RuntimeError as error:
            print(error, file=sys.stderr)
            return 2
        if status == "created":
            print(f"Created Apple Photos album: {args.album}")
        else:
            print(f"Apple Photos album already exists: {args.album}")
        return 0

    if args.populate_all:
        try:
            total, before, after = populate_album_with_all_items(args.album)
        except RuntimeError as error:
            print(error, file=sys.stderr)
            return 2
        print(f"Library items found: {total}")
        print(f"Album count before: {before}")
        print(f"Album count after: {after}")
        return 0

    try:
        items = list_album_items(args.album)
    except RuntimeError as error:
        print(error, file=sys.stderr)
        return 2

    if args.dry_run:
        print_dry_run(args.album, output_root, items)
        return 0 if items else 1

    return export_album(args.album, output_root, items)


if __name__ == "__main__":
    raise SystemExit(main())
