# E@SY File Types

## .easy

Purpose:
E@SY source code.

Format:
UTF-8 text.

MIME/media type:
`text/vnd.easylang.source; charset=utf-8`

IANA status:
Pending IANA registration.

Typical behaviour:
Opens in the E@SY editor.

## .easyc

Purpose:
Compiled E@SY game bytecode/package.

Format:
JSON bytecode/package format.

Required magic:
`"EASYBC"`

MIME/media type:
`application/vnd.easylang.bytecode+json`

IANA status:
Pending IANA registration.

Typical behaviour:
Runs in the E@SY runtime after validation.

## Important Note

Browsers do not execute `.easy` or `.easyc` files natively. These files are
executed by the installed E@SY runtime, or by a JavaScript/WebAssembly E@SY
runtime that explicitly loads and validates them.

## Security

Treat `.easyc` files as executable game content. Validate the magic value,
version, opcodes, constants, memory use, and runtime permissions before
execution.

Technical identifiers use `easylang` or `EasyLang`; the public display name is
E@SY.

For a formal IANA-style media type registration template, see
[E@SY Media Type Registration Specification](iana-media-type-registration.md).
