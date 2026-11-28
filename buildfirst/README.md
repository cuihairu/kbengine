# buildfirst — first-version build system for kbengine 0.1.2

This branch exists to build the **original first version** of kbengine
(upstream tag-less commit `080fd4f0b1fec20233c38a3600f8da3c26542444`,
which is the upstream "0.1.2" version) on modern toolchains:

- **Linux**: native Makefile build (no cmake in that era), gcc 15
- **Windows**: VS2008-era `.vcproj/.sln` upgraded to VS2026-era `.vcxproj/.sln`
  via a stdlib-Python converter (see `tools/`), built with MSBuild

Binary artifacts for both platforms are published as release assets on the
`0.1.2` tag of this fork. You do **not** need to build anything to test:
see "Downloading prebuilt binaries" below.

Source modifications live directly on this `buildfirst` branch; the master
branch stays clean. The tag points at the untouched upstream commit.

## Layout

| Path | Purpose |
|---|---|
| `tools/vcxproj-convert.py` | VS2008 `.vcproj` -> `.vcxproj` converter (stdlib only) |
| `BUILD-LINUX.md` | Linux build steps + deviations |
| `BUILD-WINDOWS.md` | Windows build steps + deviations |
| `fetch-binaries.sh` | bash: download + verify release assets for testing |
| `fetch-binaries.ps1` | PowerShell: same for Windows hosts |

## Downloading prebuilt binaries (testing)

```bash
./fetch-binaries.sh          # downloads kbengine-0.1.2-linux64.tar.gz + SHA256SUMS, verifies
```

Then point `KBE_ROOT` at the extracted tree and start server apps from
`kbe/bin/Hybrid64/` (Linux) or `kbe/bin/Hybrid/` (Windows). See the docs
above for the full environment-variable contract.

## Why not cmake

kbengine 0.1.2 predates its cmake era: Linux ships plain recursive
Makefiles, Windows ships a VS2008 solution (`kbengine_vs90.sln` +
`.vcproj`). This branch preserves that property and only adapts the
build to modern compilers/toolchains; it does not introduce a new build
system.
