"""Check a Chrome Manifest V3 release ZIP without unpacking it."""

import argparse
import json
import re
import sys
import zlib
from pathlib import PurePosixPath
from zipfile import BadZipFile, ZipFile


def valid_version(value):
    if not isinstance(value, str):
        return False
    parts = value.split(".")
    return (
        len(parts) <= 4
        and any(part != "0" for part in parts)
        and all(re.fullmatch(r"0|[1-9][0-9]{0,4}", p) and int(p) <= 65535 for p in parts)
    )


def check_manifest(manifest, files):
    errors = []

    def resource(field, path):
        if not isinstance(path, str) or not path:
            errors.append(f"{field} needs a file path")
            return
        relative = PurePosixPath(path.lstrip("/"))
        if ".." in relative.parts or str(relative) not in files:
            errors.append(f"{field} references a missing or invalid file {path!r}")

    def icons(field, value):
        if not isinstance(value, dict):
            errors.append(f"{field} must map sizes to paths")
            return
        for size, path in value.items():
            resource(f"{field}[{size!r}]", path)

    if not isinstance(manifest, dict):
        return ["manifest.json must contain an object"]
    version = manifest.get("manifest_version")
    if not isinstance(version, int) or version != 3:
        errors.append("manifest_version must be the integer 3")
    if not isinstance(manifest.get("name"), str) or not manifest["name"].strip():
        errors.append("name must be a non-empty string")
    if not valid_version(manifest.get("version")):
        errors.append("version must be a valid Chrome extension version")
    icons("icons", manifest.get("icons", {}))
    for section, key in (("action", "default_popup"), ("background", "service_worker")):
        config = manifest.get(section, {})
        if not isinstance(config, dict):
            errors.append(f"{section} must be an object")
            continue
        if key in config:
            resource(f"{section}.{key}", config[key])
        if section == "action" and "default_icon" in config:
            icon = config["default_icon"]
            if isinstance(icon, str):
                resource("action.default_icon", icon)
            else:
                icons("action.default_icon", icon)

    scripts = manifest.get("content_scripts", [])
    if not isinstance(scripts, list):
        return errors + ["content_scripts must be an array"]
    for index, script in enumerate(scripts):
        if not isinstance(script, dict):
            errors.append(f"content_scripts[{index}] must be an object")
            continue
        for key in ("js", "css"):
            paths = script.get(key, [])
            field = f"content_scripts[{index}].{key}"
            if not isinstance(paths, list):
                errors.append(f"{field} must be an array")
                continue
            for path in paths:
                resource(field, path)
    return errors


def invalid_constant(token):
    raise ValueError(f"{token} is not a JSON number")


def check_zip(path):
    with ZipFile(path) as archive:
        names = [entry.filename for entry in archive.infolist() if not entry.is_dir()]
        files = set(names)
        if "manifest.json" not in files:
            return ["Place manifest.json at the ZIP root"]
        if len(files) != len(names):
            return ["ZIP contains duplicate file names"]
        if archive.getinfo("manifest.json").file_size > 1024 * 1024:
            return ["manifest.json exceeds the checker's 1 MiB limit"]
        try:
            text = archive.read("manifest.json").decode("utf-8-sig")
            manifest = json.loads(text, parse_constant=invalid_constant)
        except (ValueError, RecursionError) as error:
            return [f"Cannot parse manifest.json ({error})"]
        return check_manifest(manifest, files)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", help="path to an extension ZIP")
    args = parser.parse_args()
    try:
        errors = check_zip(args.archive)
    except (BadZipFile, OSError, RuntimeError, ValueError, EOFError, zlib.error) as error:
        errors = [f"Cannot read ZIP ({error})"]
    for error in errors:
        print(f"ERROR {error}", file=sys.stderr)
    if errors:
        return 1
    print("OK  Manifest and checked file references passed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
