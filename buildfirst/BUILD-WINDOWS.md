# Building kbengine 0.1.2 on modern Windows

Base: upstream kbengine `080fd4f0b1fec20233c38a3600f8da3c26542444` (0.1.2).
The 0.1.2 Windows build is a **VS2008 solution** (`kbengine_vs90.sln`,
45 `.vcproj` projects; 43 survive the conversion). VS2008/`devenv
/upgrade` cannot run on modern machines, so this branch ships a
converter that does the equivalent upgrade deterministically.

Verified toolchain: **Visual Studio 18 Enterprise**, MSBuild
`C:\Program Files\Microsoft Visual Studio\18\Enterprise\MSBuild\Current\Bin\MSBuild.exe`,
PlatformToolset **v145**, Windows SDK **10.0.26100.0**.

## Steps

```powershell
cd kbe\src
python tools\vcxproj-convert.py .      # generates kbengine_v18.sln + 43 .vcxproj
& "C:\Program Files\Microsoft Visual Studio\18\Enterprise\MSBuild\Current\Bin\MSBuild.exe" `
    kbengine_v18.sln /p:Configuration=Release /p:Platform=Win32 /m /v:m /nologo
```

The converted solution keeps the upstream project set: vendored
third-party libs (python 3.2 PCbuild, openssl 0.9.8g, apr/aprutil,
log4cxx, expat, jsoncpp, jwsmtp, tmxparser, zip, sigar) + KBE libs +
server apps + tools.

## Source deviations (VS2008 -> VS18 C++ semantics)

1. **`std::tr1` removal** (7 headers + 11 source files): C++11 folded
   tr1 into `std::` — headers: `lib/cstdkbe/platform.hpp`,
   `lib/cstdkbe/cstdkbe.hpp`, `lib/server/entity_app.hpp`,
   `lib/server/callbackmgr.hpp`, `lib/pyscript/vector3.hpp`,
   `lib/entitydef/entity_mailbox.hpp`, `lib/entitydef/entities.hpp`;
   sources: every `.cpp` that said `std::tr1::` or
   `#include <tr1/...>`.

2. **C++11 user-defined-literal suffix collision**: `"..."PRIu64`
   etc. parsed as UDL; a space is inserted between the string literal
   and the macro (`server/baseapp/baseapp.cpp`,
   `lib/entitydef/entity_mailbox.cpp`, `lib/entitydef/datatype.cpp`,
   `lib/db_mysql/entity_table_mysql.cpp`, plus the earlier 30-file
   sweep). Both platforms now compile as C++11 or later (Linux uses
   `-std=gnu++11`), where a string literal followed by an identifier
   is parsed as a user-defined literal, so every platform hits this.

3. **UCRT rename** — `lib/python/Modules/timemodule.c`: the
   `tzname`/`timezone`/`daylight` -> `_tzname`/... defines were gated
   on `__BORLANDC__`; gate extended with `|| defined(_MSC_VER)`.

4. **`_Py_HashSecret_Initialized`** — declared in `Include/object.h`
   only under `Py_DEBUG`; `Modules/Python/random.c` definition made
   non-static, `Modules/_datetimemodule.c` gets an explicit `extern`
   declaration (non-debug MSVC build hits C2065 otherwise).

5. **`wcstok` 3-arg** — `Modules/main.c` used the 2-arg MSVCRT form;
   patched to the standard 3-argument form with state pointer.

6. **`resmgr/resmgr.cpp`** — `MessageBox` -> `MessageBoxW` (wide
   literals passed to the A variant under modern SDK).

7. **apr / apr-util generated headers** — committed pre-generated
   (upstream expects configure or a custom step to do this):
   - `apr/include/apr.h` from `apr.hw`
   - `apr/encoding/apr_escape_test_char.h` produced by compiling and
     running `apr/tools/gen_test_char.c`
   - `apr-util/include/apu.h` + `apu_want.h` + `apr_ldap.h` from
     their `.hw` templates
   - `apr-util/include/apu_config.h` from `include/private/apu_config.hw`
   - `apr-util/include/private/apu_select_dbm.h` from
     `include/private/apu_select_dbm.hw`

8. **`make_buildinfo.exe`** — pythoncore's PreLinkEvent runs
   `$(SolutionDir)make_buildinfo.exe`, which upstream builds from
   `lib/python/PCbuild/make_buildinfo.vcproj`; that project is not in
   the solution, so the exe is compiled once beforehand:
   `cl /nologo /O2 /Fe:make_buildinfo.exe lib\python\PCbuild\make_buildinfo.c advapi32.lib`
   after `vcvarsall.bat x86` (registry helpers live in advapi32).
   Note: `vcvarsall.bat` must be `call`ed WITHOUT output redirection —
   redirecting its output breaks its environment initialization.
   Related converter fix: the upstream vcproj's PreLinkEvent reads
   `$(IntDir)\&quot;` — the trailing backslash escapes the closing
   quote and `make_buildinfo.exe` receives a mangled argv (PreLinkEvent
   fails as error 9009). The converter strips the backslash.

9. **`lib/helper/script_loglevel.hpp`** — upstream guards the
   `log4cxx::ScriptLevel` class with `#ifndef NO_USE_LOG4CXX` but its
   `#else` branch is empty, while `lib/server/entity_app.hpp` uses
   `log4cxx::ScriptLevel::SCRIPT_*` in a template body. The empty
   branch now defines a minimal `log4cxx::ScriptLevel` enum shim
   (values 21000-21004, mirroring `Level::INFO_INT + 1000..1004`) so
   the `KBEngine.LOG_TYPE_*` Python constants survive a log4cxx-free
   build. Same shim covers `lib/helper/debug_helper.cpp`'s constructor
   initializer (`scriptMsgType_`), which was unguarded.

10. **`lib/cstdkbe/strutil.cpp`** — `char2wchar` passed the allocated
    BYTE count as `mbstowcs`' third argument, but that limit counts
    `wchar_t` elements (shared source with Linux; on glibc the
    over-limit triggers a `_FORTIFY_SOURCE` abort, on Windows it is
    a silent 4x overflow potential). The limit is now
    `len / sizeof(wchar_t)`.

## Solution contents (deviations)

The converted solution drops three upstream projects:

- **`guiconsole`** — MFC application (`afxwin.h`); modern VS installs
  ship without the MFC component, and it is a GUI console tool, not
  part of the server deliverable. To build it, install the
  "C++ MFC for v145 build tools" component, re-add the project and
  convert it.
- **`client_lib`** — STAYS in the solution: the bots app derives from
  its `ClientObjectBase` and links `client_lib.lib`. Its
  `clientapp.cpp` compiles fine under `NO_USE_LOG4CXX` because the
  only log4cxx touches are the `log4cxx::ScriptLevel::SCRIPT_*`
  constants, which the shim in deviation 9 covers.
- **`log4cxx`** — under `NO_USE_LOG4CXX` nothing links it; the
  upstream repository only ships a prebuilt 2013 `log4cxx.lib` whose
  VS2008 C++ ABI does not match a modern MSVC build.

## Converter notes (`tools/vcxproj-convert.py`)

Pure-stdlib Python. Handles: ConfigurationType/RuntimeLibrary/
DebugInformationFormat/UsePrecompiledHeader/Optimization/WarningLevel/
SubSystem/TargetMachine mappings; per-config `Condition` on every
PropertyGroup/ItemDefinitionGroup child (MSBuild requires it); list
attribute normalization (VS2008 commas -> MSBuild semicolons) for
include/library dirs; `.vsprops` property sheets with **recursive**
inheritance chains (`pyd.vsprops` -> `pyproject.vsprops` etc.),
UserMacros promoted to the UserMacros PropertyGroup; per-file
`FileConfiguration` (ExcludedFromBuild/CustomBuild); gb2312-encoded
sources; `$(Input*)` macro rewrites. `devenv /upgrade` equivalence was
verified by building the converted solution end to end.

Mappings that are not obvious (each was a real link/build failure
before being fixed):

- **`$(ProjectName)`** — VS2008 resolves it to the solution-visible
  project name ("resmgr"); MSBuild resolves it to the project FILE
  name ("resmgr90" — kbengine appends "90" to its vcproj file names).
  Left alone, every output became `<name>90.lib/.exe` and the apps'
  dependency lists stopped matching (LNK1181). The converter
  substitutes the literal with the real name at generation time.
- **Link default libraries** — VS2008 links the 12 default libs
  (kernel32 .. odbccp32) ON TOP of the project's list; an explicit
  MSBuild list REPLACES `CoreLibraryDependencies` instead. Without
  the fix every app misses advapi32/gdi32/shell32 (LNK2019 Reg*/
  Token*/ShellExecute families). The converter prepends the chain,
  like `devenv /upgrade` does.
- **`.vsprops` sheets are per-configuration** — merging them into one
  project-wide dict leaked python's `x64.vsprops` (`_WIN64;_M_X64`,
  `/USECL:MS_OPTERON`) into the Win32 toolchain, producing objects
  whose stdcall symbols lost the leading underscore and could not
  resolve against the x86 import libraries. Sheets are now parsed
  and merged per configuration.
- **OpenSSL debug info** — libeay32/ssleay32 compile ~1600 files into
  one shared PDB; parallel CL tasks hit C1090 (PDB API failure) on
  it. Both projects are switched to `/Z7` (embedded, no shared PDB).
- **`#pragma comment(lib)` sln edges** — `lib/network/websocket_protocol.cpp`
  pulls `libeay32.lib`/`ssleay32.lib` via `#pragma comment`, which appears
  on no vcxproj link line. Every app linking `network.lib` therefore gets
  the two OpenSSL projects injected as sln-level `ProjectDependencies`;
  without the edges a cold parallel build links apps before the OpenSSL
  archives exist (LNK1104 "cannot open libeay32.lib"). The converter also
  maps each app's explicit `.lib` link entries to their owning projects'
  GUIDs and adds those edges.
- **App dependency lists follow the Linux Makefile's `MY_LIBS`** —
  several VS2008 app projects under-list libs that only resolved
  through manual IDE references (bots needs `server.lib` for the
  `Singleton<ServerConfig>` statics and `client_lib.lib` for
  `ClientObjectBase`; dbmgr needs `entitydef`/`db_mysql`). The
  MY_LIBS-derived libs are also put FIRST, in Makefile order:
  bots links both client_lib (whose clientapp.o defines
  `g_componentType` and friends) and server (whose serverapp.o
  defines them too) — client_lib first satisfies the globals from
  clientapp.o so serverapp.o is never extracted (LNK2005 otherwise;
  identical to the Linux ld behavior).
- **`OptimizeReferences` / `EnableCOMDATFolding`** map to the strings
  `"true"`/`"false"`, not the IDE dropdown labels ("References"/
  "COMDATFolding") — the MSBuild `Link` task parameters are
  `System.Boolean` and MSB4030 rejects anything else.
- **`PreprocessorDefinitions`** gets `%(PreprocessorDefinitions)`
  appended. Without the token the explicit per-project list *replaces*
  the default define chain, and the `UNICODE;_UNICODE` defines driven
  by `<CharacterSet>Unicode</CharacterSet>` never reach the compiler:
  `CreateProcess`/`wsprintf`/`MessageBox` resolve to their ANSI
  variants while the source passes `wchar_t` buffers (a C2664 family
  across every server `main.cpp`). This mirrors what a real
  `devenv /upgrade` emits.
- **`LOG4CXX_STATIC` is rewritten to `NO_USE_LOG4CXX`** in every
  compiler define list — see the solution-contents section above.

## Known-good verification

MSBuild completes with 0 errors; `kbe/bin/Hybrid/` contains all 11
server apps (baseapp, baseappmgr, cellapp, cellappmgr, dbmgr,
loginapp, kbmachine, bots, messagelog, resourcemgr, billingsystem);
`libeay32.lib`/`ssleay32.lib` build from the vendored OpenSSL 0.9.8g
sources. Verification scope is build-only: the runtime cluster
acceptance run was done on the Linux binaries (see BUILD-LINUX.md);
the Windows executables have not had a dedicated cluster run.
