# Desktop test package preparation

Production backup and the user's manual Railway secret Apply remain pending.
No production mutation or package publication occurred during this preparation.

`sign_desktop_release.py` now accepts exactly one of `--key-file` or
`--dpapi-key-file`. The latter calls current-user Windows DPAPI and passes the
decrypted seed directly to Ed25519 in process memory. It creates no plaintext
key file, prints no key material, rejects mismatched public keys, and refuses an
existing output before loading a key. Native decrypt errors are replaced with a
fixed diagnostic. Process memory is not claimed to be securely zeroized.

Three local tests passed using a freshly generated ephemeral fixture key and a
temporary DPAPI blob: signature verification, tampered/decryption failure,
foreign signing key, mutually exclusive sources and overwrite prevention.
The real custody file was not opened and no real manifest was signed.

Future authorized signing command shape (placeholders are intentionally not runnable):

```text
python development/sign_desktop_release.py --dpapi-key-file <protected-blob> --key-id css-desktop-v1 --version <approved-test-version> --released-at <approved-UTC-timestamp> --output <new-manifest-path>
```

Feature dates remain optional and must contain approved feature identifiers/dates.
The tool validates the signature immediately. Copy only its public signed output
into the test package's isolated source tree. Do not add the DPAPI blob, encrypted
recovery backup, private signing tools or private seed to a desktop package.

Local prerequisites found: Python 3.14, PyInstaller, pefile, customtkinter,
cryptography (test environment), yt-dlp/ejs, pywin32; Deno 2.9.6 and NSIS 3.11
under the existing desktop project's development/tools directory. Existing
FFmpeg/ffprobe and VLC DLL/plugin roots exist in the beta6 build tree and are
read-only candidate inputs, subject to architecture/hash/license verification.
The currently selected Python search path lacks tkinterdnd2 and python-vlc;
resolve from an existing verified environment or install pinned requirements
into an isolated test-build environment before building. No paid builder/CI
was invoked. No runtime or dependency was downloaded during this checkpoint.

The repository remains beta11 with a null release manifest. Build the next test
candidate from an isolated source copy with a distinct version after the web
release gate clears; never overwrite the existing beta11 package/catalog.
Verify bundled public key and cryptography, free quota admission, invalid-license
rejection, and synthetic subscription/perpetual scenarios in the packaged app.
Run acceptance against temporary user data. Do not grant production Pro for tests.
