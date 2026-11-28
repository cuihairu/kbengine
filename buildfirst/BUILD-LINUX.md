# Building kbengine 0.1.2 on modern Linux

Base: upstream kbengine `080fd4f0b1fec20233c38a3600f8da3c26542444` (0.1.2).

Verified toolchain: Ubuntu with **gcc 15.2.0**, GNU make, libtirpc.
No cmake — the 0.1.2 tree uses its own recursive Makefiles
(`kbe/src/Makefile` -> `lib/`, `server/`, `tools/`, `examples/`).

## Steps

```bash
git checkout buildfirst          # this branch
# one-time prerequisite: jwsmtp has no in-tree kbe Makefile, only autotools
cd kbe/src/lib/third_party/jwsmtp
chmod +x configure config.guess config.sub install-sh missing depcomp
./configure CXXFLAGS="-O2 -std=gnu++11 -fpermissive"
make -C jwsmtp/jwsmtp           # produces jwsmtp/jwsmtp/.libs/libjwsmtp.a
cp jwsmtp/jwsmtp/.libs/libjwsmtp.a ../../../../libs/
# main build
cd kbe/src
make NO_USE_LOG4CXX=1            # all server apps land in kbe/bin/Hybrid64/
```

`NO_USE_LOG4CXX=1` is required on Linux: the upstream repository
ships **prebuilt** 2013-era static archives in `kbe/src/libs/`
(`liblog4cxx64.a`, `libapr*`, `libexpat*`, `libjwsmtp.a`, ...) which
make treats as up to date and never rebuilds; the vendored log4cxx
build system is dead on modern toolchains. `NO_USE_LOG4CXX=1` is
kbengine's own supported switch (the apps' Makefiles honor it via
`ifndef`). Before building, delete the stale prebuilt archives that
are not referenced by any link line:
`rm kbe/src/libs/lib{apr-1,apr-1-64,aprutil-1,aprutil-1-64,expat,expat64,log4cxx,log4cxx64}.a`
(the committed `buildfirst` tree already has them removed; the
prebuilt `libjwsmtp.a` is replaced by the fresh autotools build in the
step above).

`KBE_ROOT` is derived automatically by the Makefile
(`$(subst /kbe/src,,$(CURDIR))`), so building in place just works.

Output: static libs in `kbe/src/libs/`, server binaries in
`kbe/bin/Hybrid64/`. The release tarball strips the binaries (`strip`)
to fit GitHub's 100 MB asset limit.

## Deviations from upstream (all required for gcc 15 / glibc 2.42)

All paths relative to `kbe/src/`:

1. **`build/common.mak`** — compiler flag modernization:
   - add `-std=gnu++11 -fpermissive`: the `std::tr1::` spellings were
     replaced by plain `std::` (C++11 folded tr1 in; the Windows build
     compiles the same sources as C++14), and gcc14+ rejects the old
     syntax by default
   - downgrade to warnings: `-Wno-error=register -Wno-error=overloaded-virtual
     -Wno-error=literal-suffix -Wno-error=write-strings`
   - add `-I/usr/include/tirpc` (glibc dropped SunRPC headers; libtirpc
     provides them) and `LDLIBS += -ltirpc` next to `-lsigar` (sigar's
     `clntudp_create`/`xdr_void` etc. live in libtirpc since glibc 2.26)

2. **`lib/third_party/sigar/linux/linux_sigar.c`** — add
   `#include <sys/sysmacros.h>` (`major`/`minor` became macros in
   `<sys/sysmacros.h>` only).

3. **Python 3.2 (vendored)**:
   - `Include/pyconfig.h` + `pyconfig.h`:
     - `#define MAJOR_IN_SYSMACROS 1` pinned (posixmodule.c needs it
       for `major`/`minor`/`makedev`)
     - `HAVE_STROPTS_H` undefined (glibc removed `<stropts.h>`)
     - **`WITH_PYMALLOC` undefined** — critical: pymalloc returns
       8-byte-aligned blocks, but gcc 15 assumes malloc results are
       16-byte-aligned and emits `movaps` for inlined zeroing;
       without this the interpreter segfaults at startup inside
       `PyType_GenericAlloc`
   - `Modules/Setup`: `_ssl` block commented out — the vendored
     OpenSSL 0.9.8g build system no longer generates a working
     Makefile (object paths like `/xxx.o`), so `_ssl` cannot link.
     A game server does not need Python SSL.
   - top-level `Makefile`: `OPT` changed from `-O3` to `-O2`
   - **the pins are enforced at the configure level, not only in the
     committed generated files**: a fresh checkout regenerates
     `Makefile`/`pyconfig.h` (mtime ordering after clone) and the
     regenerated values must already be correct. The committed
     `configure` script is patched: pymalloc defaults to OFF (the
     `m` ABI suffix is added unconditionally so `libpython3.2m`
     keeps its name) and the gcc `OPT` default is `-O2`. Without
     this, a regenerated `pyconfig.h` re-enables pymalloc and the
     interpreter segfaults. `Modules/config.c` is committed in its
     regenerated (`_ssl`-less) form. `Makefile` itself is not
     patched: it carries per-machine absolute paths that every build
     regenerates (upstream commits one with its own build paths)
     and the patched configure reproduces the committed values.
   - `install-sh`, `configure`, `config.guess`, `config.sub`: needs
     `chmod +x` (lost exec bit in packaging)
   - Python interpreter at `lib/python/python` builds and runs
     (`./python -c 'print(1+1)'` is the smoke test)

4. **`build/common.mak`**:
   - add `export KBE_CONFIG` below the default config block: the
     openssl sub-Makefiles build objects into `$(KBE_CONFIG)/`, but
     nothing exported the variable to sub-makes, so objects landed at
     `/xxx.o` (permission denied)
   - add `-fgnu89-inline` to `CFLAGS`: sigar's `SIGAR_INLINE` expands
     to plain `inline`; under C99+ inline semantics that produces no
     external definition (`sigar_skip_multiple_token` etc. unresolved
     at link), gnu89 inline restores the behavior the code was
     written against
   - server binary link rule (`$(LINK.cc) -o $@ ...` in the
     `$(OUTPUTDIR)/$(BIN)` rule) gets `-no-pie`: gcc 15 defaults to
     PIE and vendored non-PIC static libs (log4cxx) fail with
     `R_X86_64_32S can not be used when making a PIE object`. Note
     `-no-pie` must NOT go into plain `LDFLAGS` — it leaks into
     python's shared-module links (via `PY_LDFLAGS`) and breaks them
     with false undefined-symbol errors
   - `LDFLAGS += -export-dynamic` unchanged otherwise

5. **OpenSSL 0.9.8g (vendored)**:
   - top-level `Makefile` CFLAG: `-DTERMIO` replaced by `-DTERMIOS`
     (glibc removed `<termio.h>`; openssl's termios branch is
     equivalent)
   - `crypto/ui/ui_openssl.c`: the `#if defined(linux) && !defined(TERMIO)`
     block that force-switches Linux to the termio path now also
     requires `!defined(TERMIOS)` so the Makefile's `-DTERMIOS`
     survives it
   - the library IS built on Linux (`libcrypto.a`/`libssl.a` are hard
     dependencies of `libnetwork.a`); only the Python `_ssl` module is
     dropped: the Setup entry links against `-L$(SSL)/lib`, a
     directory the build never populates (archives go to
     `kbe/src/libs/`), so upstream's own build silently skipped
     `_ssl` as a failed module — commenting the entry makes that
     explicit and keeps the sharedmods step clean

6. **Python `Modules/mathmodule.c`**: the internal static helper
   `sinpi` renamed to `ky_sinpi` (glibc's math.h now declares `sinpi`
   itself; the static definition collided).

7. **`lib/helper/script_loglevel.hpp`** — upstream guards the
   `log4cxx::ScriptLevel` class with `#ifndef NO_USE_LOG4CXX` but its
   `#else` branch is empty, while `lib/server/entity_app.hpp` uses
   `log4cxx::ScriptLevel::SCRIPT_*` inside a template body. With
   `NO_USE_LOG4CXX=1` the body is only diagnosed when a server
   instantiates it ("instantiating erroneous template" on baseapp).
   The empty branch now defines a minimal `log4cxx::ScriptLevel` enum
   shim (values 21000-21004, mirroring `Level::INFO_INT + 1000..1004`)
   so the `KBEngine.LOG_TYPE_*` constants survive. The same shim covers
   `lib/helper/debug_helper.cpp`'s constructor initializer
   (`scriptMsgType_`), which was unguarded.

8. **OpenSSL archive layout**: the crypto library is assembled across
   two locations — most crypto subdirectory Makefiles ar their objects
   into `libs/libcrypto.a` (`LIBDIR= libs/`), but 11 of them
   (dsa, cast, mdc2, dh, rc5, des, seed, camellia, md2, rc2, rc4)
   hardcode `LIB=$(TOP)/libcrypto.a`, i.e. an archive in the openssl
   root that `lib/Makefile` never ships. Those 11 Makefiles now point
   at `$(KBE_ROOT)/kbe/src/libs/libcrypto.a` and set
   `LIBDIR= $(KBE_ROOT)/kbe/src/libs` so libnetwork's SSL dependency
   finds DSA/DH symbols. Caution when rebuilding after a failed run:
   each subdirectory keeps a `lib` stamp file even when its objects
   never made it into the archive, leaving a mixed state — delete the
   stamps (`find crypto -maxdepth 2 -name lib -type f -delete`) and
   the stale `libcrypto.a` before restarting.

9. **`lib/Makefile`**: unchanged — `client_lib` IS built. The bots app
   derives from its `ClientObjectBase` and links it, and its
   `clientapp.cpp` compiles under `NO_USE_LOG4CXX=1`: the only log4cxx
   references are the `log4cxx::ScriptLevel::SCRIPT_*` constants,
   which the shim in deviation 7 covers.

10. **`build/common.mak`**: `MYSQL_CONFIG_PATH` hardcoded the 2013-era
    distro layout (`/usr/lib64/mysql/mysql_config`); on modern systems
    `mysql_config` lives in `$PATH` (mysql/mariadb client dev package).
    Both paths now say `mysql_config`. Note the system mysql client
    becomes a runtime dependency of `dbmgr` (dynamically linked, as
    upstream intended).

11. **jwsmtp `mailer.cpp`**: add `#include <cstring>` (`strcpy` was
    only visible through transitive includes on old gcc; gcc 15
    headers no longer provide it implicitly).

12. **`lib/cstdkbe/strutil.cpp`** — `char2wchar` passed the allocated
    BYTE count as `mbstowcs`' third argument, but that limit counts
    `wchar_t` elements. The 4x-too-large limit lets glibc's
    `_FORTIFY_SOURCE` `__mbstowcs_chk` abort every EntityApp-derived
    server (baseapp, cellapp) at startup with
    `*** buffer overflow detected ***`. The limit is now
    `len / sizeof(wchar_t)`; `wchar2char`'s `wcstombs` counts bytes
    and was already correct.

13. **OpenSSL `opensslconf.h`** — upstream commits a stale pair
    (`include/openssl/opensslconf.h` and `crypto/opensslconf.h`)
    that hard-disables CAST/DES/DH/DSA/MD2/RC2/RC4 (`#define
    OPENSSL_NO_MD2` etc.), so `crypto/md2` aborts with
    `#error MD2 is disabled.` and `libcrypto.a` never completes.
    Both copies are replaced with the output of
    `perl Configure linux-x86_64 no-asm no-shared` — the same
    platform the committed top-level openssl `Makefile` was
    generated for — and committed, like the Windows apr headers
    (see BUILD-WINDOWS.md deviation 7). `crypto/buildinf.h` needs
    no care: the crypto Makefile regenerates it on every build.

Note on the remaining prebuilt archives: the upstream repository also
ships 2013-era prebuilt `libapr-1.a`/`libaprutil-1.a`/`libexpat.a`
(plus 64-bit variants) in `kbe/src/libs/`. Those are pure C, so their
ABI is stable and they link fine with gcc 15 — the C++ archives
(`liblog4cxx*.a`, `libjwsmtp.a`) were the ABI-dead ones: the former is
replaced by `NO_USE_LOG4CXX=1`, the latter by the autotools build
above. Nothing on the server link lines references apr/expat anyway.

## Known-good verification

- `make NO_USE_LOG4CXX=1` completes with exit 0
- `kbe/bin/Hybrid64/` contains all 11 server apps (baseapp,
  baseappmgr, cellapp, cellappmgr, dbmgr, loginapp, kbmachine, bots,
  messagelog, resourcemgr, billingsystem)
- `lib/python/python -c 'print(1+1)'` -> `2`
- full cluster run: with `KBE_ROOT`/`KBE_RES_PATH` (pointing at the
  upstream `demo/res` assets), `KBE_HYBRID_PATH`, and a reachable
  MySQL for dbmgr, `start.sh` brings up 12 processes (3 baseapp,
  3 cellapp + 6 manager/tools processes) and they stay up; loginapp
  listens on 20013, baseapps on 20015-20017, cellapps on 50000-50002.
  `chmod +x start.sh kill.sh` first — upstream commits them as 100644,
  and a non-executable launcher fails silently. dbmgr creates the
  entity tables (`tbl_Account`, `tbl_Avatar`, ...) on first contact
  with the database.
- bots login tool: started against a settled cluster it registers
  accounts through loginapp/dbmgr into `tbl_Account` (verified);
  started within the first seconds of `start.sh` bootstrap it can
  abort on `Singleton<Config>::getSingleton()` — start it after the
  manager processes are up.
