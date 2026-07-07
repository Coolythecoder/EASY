# E@SY Language Support for VS Code

Language support for the E@SY game programming language.

## Features

- `.easy` file recognition with language ID `easylang`.
- Conservative `.easy` TextMate syntax highlighting with scope
  `source.easylang`.
- `.easyc` file recognition with language ID `easylang-bytecode`.
- JSON-compatible `.easyc` highlighting with scope
  `source.easylang-bytecode`.
- `.easyc` JSON, magic, and version validation.
- Commands to validate, run, build, and open file type documentation.
- Configurable E@SY executable path.

## File Types

### .easy

- Purpose: E@SY source code.
- Format: UTF-8 text.
- MIME/media type: `text/vnd.easylang.source; charset=utf-8`.
- IANA status: pending IANA registration.

### .easyc

- Purpose: compiled E@SY game bytecode/package.
- Format: JSON.
- Required magic: `"EASYBC"`.
- MIME/media type: `application/vnd.easylang.bytecode+json`.
- IANA status: pending IANA registration.

Security note: `.easyc` files are executable game content. The extension
validates them before running, but users should only run files from trusted
sources. The E@SY runtime still performs full bytecode validation.

## Commands

- `E@SY: Validate Current File`
- `E@SY: Run Current File`
- `E@SY: Build Current File`
- `E@SY: Open File Type Documentation`

Run uses the real E@SY CLI:

- `.easy` -> `easylang run <file>`
- `.easyc` -> `easylang exec <file>`

Build uses the current E@SY bytecode compiler command:

- `.easy` -> `easylang compile <file>`

If you use the packaged Windows executable, set `easylang.executablePath` to
the path for `easy.exe`.

## Settings

- `easylang.executablePath`: path to the E@SY compiler/runtime executable.
- `easylang.validateBytecodeOnOpen`: validate `.easyc` files when opened.
- `easylang.validateBytecodeOnSave`: validate `.easyc` files when saved.
- `easylang.validateBytecodeOnChange`: validate `.easyc` files while editing.
- `easylang.runArgs`: extra arguments for run/exec commands.
- `easylang.buildArgs`: extra arguments for compile commands.
- `easylang.trace`: extension logging level.

## Known Limitations

The `.easy` grammar is intentionally conservative. It highlights syntax
confirmed in the E@SY docs, examples, parser, and token list. TODO: expand the
grammar after the language grammar is finalized and a stable language-server
diagnostic path exists.

Source validation is not exposed as a separate no-output CLI command yet. Use
`E@SY: Build Current File` to compile and check a source file.
