# E@SY Media Type Registration Specification

This page is the public file-format reference for E@SY source files and
compiled bytecode files. It is written in an IANA-style registration format so
the project can use stable media types in tools, installers, static servers,
and editors.

IANA status:
Pending IANA registration. The E@SY media type requests have been submitted and
are waiting for approval.

E@SY is the public language name. The technical identifier `easylang` is used
for Python package names, MIME subtypes, desktop integration, and registry keys
because `@` is not portable in those places.

## Registered File Types

| File kind | Extension | Media type | Format |
| --- | --- | --- | --- |
| E@SY source | `.easy` | `text/vnd.easylang.source; charset=utf-8` | UTF-8 text |
| E@SY bytecode | `.easyc` | `application/vnd.easylang.bytecode+json` | JSON bytecode package |

The bytecode package must contain the magic value `"EASYBC"` and a supported
bytecode version.

## Source Media Type

### Registration Template

Type name:
`text`

Subtype name:
`vnd.easylang.source`

Required parameters:
None.

Optional parameters:
`charset`. E@SY source files are UTF-8. Producers should send
`charset=utf-8`.

Encoding considerations:
E@SY source files are textual UTF-8 data. They may be transported with any
encoding suitable for `text/*` media types.

Security considerations:
E@SY source files are program text. Opening a source file in an editor is not
expected to execute it, but running or compiling the file can execute user code
through the E@SY runtime. Tools should not run source files automatically just
because they were downloaded or opened.

Interoperability considerations:
Line endings may be LF or CRLF. Tools should preserve UTF-8 text and should not
rewrite paths or asset names unless requested by the user.

Published specification:
This document and `docs/file-types.md` in the E@SY project repository.

Applications that use this media type:
E@SY Studio, the E@SY command-line tools, and editor integrations.

Fragment identifier considerations:
None.

Additional information:

- Deprecated alias names for this type: none.
- Magic number: none.
- File extension: `.easy`.
- Macintosh file type code: none.

Person and email address to contact for further information:
To be filled before public submission.

Intended usage:
COMMON.

Restrictions on usage:
None.

Author:
E@SY project maintainers.

Change controller:
E@SY project maintainers.

## Bytecode Media Type

### Registration Template

Type name:
`application`

Subtype name:
`vnd.easylang.bytecode+json`

Required parameters:
None.

Optional parameters:
None.

Encoding considerations:
E@SY bytecode files are JSON documents encoded as UTF-8. The `+json` structured
syntax suffix allows generic JSON tooling to inspect the package shape.

Security considerations:
E@SY bytecode files are executable program content for the E@SY VM. Runtimes
must validate the bytecode before execution, including the magic value,
bytecode version, instruction names, constant indexes, jump targets, stack
operations, asset paths, and runtime limits. Invalid or partially loaded
bytecode must be rejected with a clear error. Browsers and operating systems
should not execute `.easyc` files natively; execution should happen only through
an explicit E@SY runtime or launcher.

Interoperability considerations:
The bytecode format is versioned. Consumers should reject unsupported versions
instead of guessing. Producers should keep JSON stable and readable for E@SY
0.x tooling.

Published specification:
This document and `docs/file-types.md` in the E@SY project repository.

Applications that use this media type:
E@SY Studio, the E@SY command-line tools, the E@SY bytecode VM, and packaged
E@SY game launchers.

Fragment identifier considerations:
None.

Additional information:

- Deprecated alias names for this type: none.
- Magic value: `"EASYBC"`.
- File extension: `.easyc`.
- Macintosh file type code: none.

Person and email address to contact for further information:
To be filled before public submission.

Intended usage:
COMMON.

Restrictions on usage:
None.

Author:
E@SY project maintainers.

Change controller:
E@SY project maintainers.

## Current Bytecode Package Shape

E@SY 0.6 bytecode packages are JSON objects with the following top-level
fields:

```json
{
  "magic": "EASYBC",
  "version": "0.1",
  "constants": [],
  "instructions": [],
  "functions": {},
  "metadata": {}
}
```

The exact instruction set is owned by the E@SY bytecode VM. Runtimes should use
the existing bytecode loader and validator instead of manually trusting JSON
fields.

## Web And Static Hosting

Static servers may use:

- `.easy` -> `Content-Type: text/vnd.easylang.source; charset=utf-8`
- `.easyc` -> `Content-Type: application/vnd.easylang.bytecode+json`

For `.easyc`, servers should also send:

```text
Content-Disposition: attachment
X-Content-Type-Options: nosniff
```

This avoids accidental browser interpretation and keeps bytecode execution an
explicit user action.
