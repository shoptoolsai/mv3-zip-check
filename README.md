# mv3-zip-check

Check the ZIP you plan to submit to the Chrome Web Store. A build can work
when loaded from a directory and still ship without its service worker,
popup or icons. This command checks the packaged files offline, without
extracting the archive or running extension code.

## Run

Use Python 3.9 or newer. The script needs only the standard library.

```sh
python3 mv3_zip_check.py path/to/extension.zip
```

If a build step drops the popup and a stylesheet, the command reports both
in one run.

```text
ERROR action.default_popup references a missing or invalid file 'ui/popup.html'
ERROR content_scripts[0].css references a missing or invalid file 'theme.css'
```

The command exits with `0` when the checks pass, `1` for a failed check or
unreadable archive, and `2` for incorrect command-line arguments.

## What it checks

- [ZIP layout](https://developer.chrome.com/docs/webstore/prepare) with a root
  `manifest.json` and no duplicate file names.
- A UTF-8 JSON object with `manifest_version` set to 3, a nonempty `name`
  and a [Chrome extension version](https://developer.chrome.com/docs/extensions/reference/manifest/version).
- Case-sensitive file names for `icons`, `action.default_icon`,
  `action.default_popup`, `background.service_worker` and the
  [content script](https://developer.chrome.com/docs/extensions/reference/manifest/content-scripts)
  `js` and `css` arrays.

The checker reads only the ZIP directory and the manifest, which it limits
to 1 MiB. It expects simple file paths relative to the extension root.
It skips HTML imports, dynamic resources and other manifest fields.
Test the extension in Chrome as well, since these checks cover only packaging.

## Test

```sh
python3 -B -m unittest -v
```

Tests build temporary ZIPs and exercise the command as a separate process.

[MIT license](LICENSE)
