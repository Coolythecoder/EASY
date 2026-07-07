# Windows File Association

E@SY registers file associations automatically per user when the Windows
installer runs or when the GUI starts.

Registered file types:

- `.easy` -> `EasyLang.Source.1` -> opens in E@SY Studio.
- `.easyc` -> `EasyLang.Bytecode.1` -> runs in the E@SY runtime after
  validation.

Technical identifiers use `EasyLang`, not `E@SY`, because `@` is not suitable
inside Windows ProgIDs.

To associate files manually:

1. Right-click a `.easy` or `.easyc` file.
2. Choose **Open with**.
3. Choose **E@SY Studio.exe**.
4. Enable **Always use this app** if you want Windows to remember it.

The installer registers:

```text
HKEY_CURRENT_USER\Software\Classes\.easy
HKEY_CURRENT_USER\Software\Classes\.easyc
HKEY_CURRENT_USER\Software\Classes\EasyLang.Source.1
HKEY_CURRENT_USER\Software\Classes\EasyLang.Bytecode.1
```

The Windows launcher and packaged executables use `assets/branding/easy.ico`
for the E@SY icon.

If associations ever need repairing, run:

```bat
easy.exe register-file-types
```
