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
| `pkg/` | start/stop wrappers shipped inside the release archives |
| `fetch-binaries.sh` | bash: download + verify release assets for testing |
| `fetch-binaries.ps1` | PowerShell: same for Windows hosts |

## Release package layout

Both archives extract a single `kbe/` directory:

```
kbe/
  start_server.sh|.bat     # env defaults + full cluster start (11 apps)
  stop_server.sh|.bat      # cluster stop
  bin/Hybrid64/            # Linux: 11 stripped server binaries + upstream launch scripts
  bin/Hybrid/              # Windows: 11 exes + libmysql.dll + dbghelp.dll
  res/                     # engine res + demo/res assets merged (single KBE_RES_PATH)
```

`kbe/res/Media` (68 MB of client media the server never opens) is not
shipped; it remains in the git tree.

Runtime requirements:

- **Linux**: dbmgr dynamically links the system MySQL/MariaDB client
  library and `libtirpc` (install `mariadb-client`/`libtirpc3` or
  their distro equivalents). dbmgr needs a reachable MySQL server
  with a `kbe` database (upstream demo settings use `kbe`/`kbe`
  on localhost).
- **Windows**: the exes are MSVC x86 builds — install the VC++
  redistributable (2015-2022 x86 covers v145-built binaries).

## Downloading prebuilt binaries (testing)

```bash
./fetch-binaries.sh          # downloads kbengine-0.1.2-linux64.tar.gz + SHA256SUMS, verifies
```

Then `cd kbe && ./start_server.sh` (Linux) or `cd kbe && start_server.bat`
(Windows). See the docs above for the full environment-variable contract.

## Why not cmake

kbengine 0.1.2 predates its cmake era: Linux ships plain recursive
Makefiles, Windows ships a VS2008 solution (`kbengine_vs90.sln` +
`.vcproj`). This branch preserves that property and only adapts the
build to modern compilers/toolchains; it does not introduce a new build
system.
