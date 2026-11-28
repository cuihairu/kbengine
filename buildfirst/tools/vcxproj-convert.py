#!/usr/bin/env python3
"""Convert VS2008 .vcproj projects (and the solution) to MSBuild .vcxproj format.

Equivalent of `devenv kbengine_vs90.sln /upgrade`, for when devenv is blocked
by an expired license. Targets PlatformToolset v145 / SDK 10.0.26100.0.
"""
import os
import re
import sys
import xml.etree.ElementTree as ET

SRC = sys.argv[1] if len(sys.argv) > 1 else "/tmp/kbe-first/kbe/src"
TOOLSET = "v145"
SDK = "10.0.26100.0"

CONFIG_TYPES = {
    "0": "Makefile",
    "1": "Application",
    "2": "DynamicLibrary",
    "4": "StaticLibrary",
    "10": "Utility",
}
CHARSETS = {"0": None, "1": "Unicode", "2": "MultiByte"}
RUNTIME = {
    "0": "MultiThreaded",
    "1": "MultiThreadedDebug",
    "2": "MultiThreadedDLL",
    "3": "MultiThreadedDebugDLL",
}
OPTIMIZATION = {"0": "Disabled", "1": "MinSpace", "2": "MaxSpeed", "3": "Full"}
DEBUG_FMT = {"0": "Disabled", "1": "OldStyle", "3": "ProgramDatabase", "4": "EditAndContinue"}
PHP = {"0": "NotUsing", "1": "Create", "2": "Use"}
SUBSYSTEM = {"0": None, "1": "Console", "2": "Windows"}
TARGET_MACHINE = {"1": "MachineX86", "17": "MachineX64"}
WARNING_LEVEL = {"0": "DisableSpecificWarnings", "1": "Level1", "2": "Level2", "3": "Level3", "4": "Level4"}

INPUT_MACROS = {
    "$(InputName)": "%(Filename)",
    "$(InputDir)": "%(RootDir)%(Directory)",
    "$(InputExt)": "%(Extension)",
    "$(InputPath)": "%(Identity)",
    "$(InputFileName)": "%(Filename)%(Extension)",
    "$(InputName)": "%(Filename)",
}

warnings_log = []


def note(msg):
    warnings_log.append(msg)


def sub_macros(s):
    for old, new in INPUT_MACROS.items():
        s = s.replace(old, new)
    return s


def split_cfg(name):
    return name.split("|", 1)


def el(tag, text=None, **attrs):
    e = ET.Element(tag)
    if text is not None:
        e.text = text
    for k, v in attrs.items():
        e.set(k, v)
    return e


def cfg_condition(cfg, plat):
    return f"'$(Configuration)|$(Platform)'=='{cfg}|{plat}'"


def convert_tool(parent, tag, tool, cfg, plat):
    """Convert a VS2008 Tool element into a vcxproj metadata element."""
    attrs = dict(tool.attrib)
    name = attrs.pop("Name", "")
    if not attrs:
        return  # empty tool: defaults are fine
    meta = el(tag)
    for k, v in attrs.items():
        v = sub_macros(v)
        if k in ("AdditionalIncludeDirectories", "AdditionalLibraryDirectories"):
            # VS2008 vcproj used commas; MSBuild needs semicolons
            v = v.replace(",", ";").replace(";;", ";")
        if name in ("VCPreBuildEventTool", "VCPreLinkEventTool", "VCPostBuildEventTool") and k == "CommandLine":
            # VS2008 vcproj bug: a trailing backslash before the closing
            # quote escapes it, so make_buildinfo.exe receives a mangled
            # argv and exits nonzero (PreLinkEvent fails as error 9009)
            v = v.replace('$(IntDir)\\' + '"', '$(IntDir)')
        if name in ("VCCLCompilerTool", "VCResourceCompilerTool") and k == "PreprocessorDefinitions":
            # NO_USE_LOG4CXX: same switch the Linux build uses; the prebuilt
            # 2013-era log4cxx.lib has a VS2008 C++ ABI and must not be linked
            v = v.replace("LOG4CXX_STATIC", "NO_USE_LOG4CXX")
            # keep the default chain flowing (UNICODE etc. from CharacterSet):
            # without the %(...) token the explicit list replaces it and
            # TCHAR APIs resolve to the ANSI variants while the source is
            # written for wide buffers (C2664 CreateProcessA/wsprintfA family)
            v = v + ";%(PreprocessorDefinitions)"
        if name == "VCCLCompilerTool":
            if k == "Optimization":
                v = OPTIMIZATION.get(v, v)
            elif k == "RuntimeLibrary":
                v = RUNTIME.get(v, v)
            elif k == "DebugInformationFormat":
                v = DEBUG_FMT.get(v, v)
            elif k == "UsePrecompiledHeader":
                v = PHP.get(v, v)
            elif k == "WarningLevel":
                v = WARNING_LEVEL.get(v, v)
            elif k in ("MinimalRebuild", "WholeProgramOptimization", "EnableIntrinsicFunctions",
                       "BufferSecurityCheck", "TreatWChar_tAsBuiltInType", "ForceConformanceInForLoopScope",
                       "RuntimeTypeInfo", "OpenMP", "SmallerTypeCheck", "EnableFunctionLevelLinking"):
                v = v.lower() if v.lower() in ("true", "false") else v
            elif k in ("AdditionalOptions", "DisableSpecificWarnings", "ForcedIncludeFiles",
                       "PrecompiledHeaderThrough", "ObjectFile", "ProgramDataBaseFileName",
                       "AssemblerListingLocation", "XMLDocumentationFileName",
                       "AdditionalIncludeDirectories", "PreprocessorDefinitions",
                       "UndefinePreprocessorDefinitions", "PrecompiledHeaderFile"):
                pass
            elif k in ("Detect64BitPortabilityProblems", "ExpandAttributedSource", "FavorSizeOrSpeed",
                       "OmitFramePointers", "EnableFiberSafeOptimizations", "ImproveFloatingPointConsistency",
                       "UndefineAllPreprocessorDefinitions", "IgnoreStandardIncludePath",
                       "SuppressStartupBanner", "CompileAs", "ExceptionHandling"):
                # ExceptionHandling numeric: 0=false 1=async? keep common ones off
                if k == "ExceptionHandling":
                    v = "Sync" if v not in ("0", "") else None
                elif k == "FavorSizeOrSpeed":
                    v = {"0": None, "1": "Speed", "2": "Size"}.get(v)
                else:
                    v = v.lower() if v.lower() in ("true", "false") else None
            else:
                note(f"{cfg}|{plat}: dropped ClCompile attr {k}={v}")
                v = None
        elif name == "VCLinkerTool":
            if k == "SubSystem":
                v = SUBSYSTEM.get(v)
            elif k == "TargetMachine":
                v = TARGET_MACHINE.get(v)
            elif k == "LinkIncremental":
                v = {"1": "true", "2": "true"}.get(v, "false")
            elif k in ("GenerateDebugInformation", "RandomizedBaseAddress", "FixedBaseAddress",
                       "DataExecutionPrevention", "SwapRunFromCD", "SwapRunFromNET",
                       "OptimizeReferences", "EnableCOMDATFolding"):
                if k in ("OptimizeReferences", "EnableCOMDATFolding"):
                    # vcproj 1 = off (default), 2 = on; the MSBuild Link task
                    # parameter is System.Boolean, not the IDE display string
                    v = {"1": "false", "2": "true"}.get(v, v)
                else:
                    v = {"0": "false", "1": "true", "2": "true"}.get(v, v.lower())
            elif k == "AdditionalDependencies":
                # MSBuild item lists are semicolon-separated: with the
                # upstream space separator the Link task resolves the whole
                # list as ONE filename (LNK1181).
                v = ";".join(t for t in re.split(r"[;\s]+", v) if t)
                # VS2008 always links the 12 default libs ON TOP of the
                # project's list; an explicit MSBuild list REPLACES
                # CoreLibraryDependencies instead (LNK2019 kernel32/
                # advapi32/gdi32/shell32 families). devenv /upgrade writes
                # the defaults into the list; do the same.
                v = ("kernel32.lib;user32.lib;gdi32.lib;winspool.lib;"
                     "comdlg32.lib;advapi32.lib;shell32.lib;ole32.lib;"
                     "oleaut32.lib;uuid.lib;odbc32.lib;odbccp32.lib;" + v)
            elif k in ("OutputFile", "AdditionalDependencies", "AdditionalLibraryDirectories",
                       "AdditionalOptions", "IgnoreAllDefaultLibraries", "IgnoreDefaultLibraryNames",
                       "ImportLibrary", "ModuleDefinitionFile", "BaseAddress", "ProgramDatabaseFile",
                       "StackReserveSize", "StackCommitSize", "HeapReserveSize", "Version",
                       "ForceFileOutput", "AdditionalManifestDependencies", "ManifestFile",
                       "DelayLoadDLLs", "EntryPointSymbol"):
                if k in ("IgnoreAllDefaultLibraries", "ForceFileOutput"):
                    v = v.lower() if v.lower() in ("true", "false") else None
            elif k == "RegisterOutput":
                v = None
            else:
                note(f"{cfg}|{plat}: dropped Link attr {k}={v}")
                v = None
        elif name == "VCLibrarianTool":
            if k in ("OutputFile", "AdditionalOptions", "AdditionalDependencies",
                     "AdditionalLibraryDirectories", "IgnoreDefaultLibraryNames", "ForceFileOutput"):
                pass
            elif k == "SuppressStartupBanner":
                v = None
            else:
                note(f"{cfg}|{plat}: dropped Lib attr {k}={v}")
                v = None
        elif name == "VCMIDLTool":
            if k in ("TypeLibraryName", "HeaderFileName", "AdditionalIncludeDirectories",
                     "PreprocessorDefinitions", "InterfaceIdentifierFileName",
                     "DLLDataFileName", "ProxyFileName", "GenerateStublessProxies"):
                pass
            else:
                v = None
        elif name == "VCResourceCompilerTool":
            if k in ("AdditionalIncludeDirectories", "PreprocessorDefinitions", "Culture"):
                pass
            else:
                v = None
        elif name in ("VCPreBuildEventTool", "VCPreLinkEventTool", "VCPostBuildEventTool"):
            if k == "CommandLine":
                v = sub_macros(v)
            elif k == "Message":
                pass
            else:
                v = None
        elif name == "VCCustomBuildTool":
            if k == "CommandLine":
                v = sub_macros(v)
            elif k in ("Outputs", "Message"):
                pass
            else:
                v = None
        else:
            v = None
        if v is not None:
            meta.set(k, v)
    if len(meta):
        pass
    if list(meta) or meta.attrib or tag in ("PreBuildEvent", "PreLinkEvent", "PostBuildEvent"):
        if tag in ("PreBuildEvent", "PreLinkEvent", "PostBuildEvent"):
            cmd = tool.get("CommandLine")
            if cmd:
                c = el("Command", sub_macros(cmd))
                meta.append(c)
                msg = tool.get("Message")
                if msg:
                    meta.append(el("Message", msg))
                parent.append(meta)
            return
        if meta.attrib or list(meta):
            meta.set("Condition", cfg_condition(cfg, plat))
            parent.append(meta)


def load_vsprops(proj_path, proj):
    """Load inherited .vsprops sheets PER CONFIGURATION.

    Returns {cfg_name: (tool_attrs, usermacros, sheet_dirs)}. In VS2008 the
    sheets are attached per configuration; merging them into one project-
    wide dict leaked the x64-only sheets (python's x64.vsprops:
    _WIN64;_M_X64, /USECL:MS_OPTERON) into the Win32 toolchain. Sheet
    chains recurse (a sheet may inherit other sheets); children apply
    before the inheriting sheet's own values.
    """
    cache = {}

    def parse_sheet(sheet_path):
        if sheet_path in cache:
            return cache[sheet_path]
        sheet = ET.fromstring(open(sheet_path, "rb").read().decode("windows-1252", "replace"))
        inherited = []
        for ref in (sheet.get("InheritedPropertySheets") or "").replace(";", ",").split(","):
            ref = ref.strip().replace("\\", "/")
            if ref:
                p = os.path.normpath(os.path.join(os.path.dirname(sheet_path), ref))
                if os.path.exists(p):
                    inherited.append(p)
                else:
                    note(f"missing vsprops sheet: {p}")
        own = (
            {tool.get("Name"): {k: v for k, v in tool.attrib.items() if k != "Name"}
             for tool in sheet.findall("Tool")},
            {um.get("Name"): um.get("Value", "") for um in sheet.findall("UserMacro")},
            {key: sheet.get(key) for key in ("OutputDirectory", "IntermediateDirectory")
             if sheet.get(key)},
        )
        cache[sheet_path] = (inherited, own)
        return cache[sheet_path]

    out = {}
    for cfg in proj.find("Configurations").findall("Configuration"):
        tool_attrs, usermacros, sheet_dirs = {}, {}, {}
        seen = []

        def merge(sheet_path):
            if sheet_path in seen:
                return
            seen.append(sheet_path)
            inherited, (ta, um, sd) = parse_sheet(sheet_path)
            for p in inherited:
                merge(p)
            for name, attrs in ta.items():
                tool_attrs.setdefault(name, {}).update(attrs)
            usermacros.update(um)
            sheet_dirs.update(sd)

        for ref in (cfg.get("InheritedPropertySheets") or "").replace(";", ",").split(","):
            ref = ref.strip().replace("\\", "/")
            if ref:
                p = os.path.normpath(os.path.join(os.path.dirname(proj_path), ref))
                if os.path.exists(p):
                    merge(p)
                else:
                    note(f"missing vsprops sheet: {p}")
        out[cfg.get("Name")] = (tool_attrs, usermacros, sheet_dirs)
    return out


def convert_configurations(root_out, proj, cfg_sheets=None):
    """Emit ProjectConfigurations, property groups and item definition groups."""
    cfg_sheets = cfg_sheets or {}
    configs_el = proj.find("Configurations")
    plat_names = [p.get("Name") for p in proj.find("Platforms")]
    proj_configs = []
    for cfg in configs_el.findall("Configuration"):
        cname, plat = split_cfg(cfg.get("Name"))
        proj_configs.append((cname, plat, cfg))

    pcs = el("ItemGroup", Label="ProjectConfigurations")
    root_out.append(pcs)
    for cname, plat, _ in proj_configs:
        pc = el("ProjectConfiguration", Include=f"{cname}|{plat}")
        pc.append(el("Configuration", cname))
        pc.append(el("Platform", plat))
        pcs.append(pc)

    root_out.append(el("Import", Project="$(VCTargetsPath)\\Microsoft.Cpp.Default.props"))

    for cname, plat, cfg in proj_configs:
        ctype = CONFIG_TYPES.get(cfg.get("ConfigurationType"), "StaticLibrary")
        charset = CHARSETS.get(cfg.get("CharacterSet"))
        pg = el("PropertyGroup", Label="Configuration")
        pg.set("Condition", cfg_condition(cname, plat))
        pg.append(el("ConfigurationType", ctype))
        if "Debug" in cname:
            pg.append(el("UseDebugLibraries", "true"))
        pg.append(el("PlatformToolset", TOOLSET))
        if charset:
            pg.append(el("CharacterSet", charset))
        pg.append(el("WholeProgramOptimization", "false"))
        root_out.append(pg)

    root_out.append(el("Import", Project="$(VCTargetsPath)\\Microsoft.Cpp.props"))
    impg = el("ImportGroup", Label="PropertySheets")
    root_out.append(impg)
    pg = el("PropertyGroup", Label="UserMacros")
    all_um = {}
    for _tools, usermacros, _dirs in cfg_sheets.values():
        all_um.update(usermacros)
    if all_um:
        for name, value in all_um.items():
            pg.append(el(name, value))
    root_out.append(pg)

    for cname, plat, cfg in proj_configs:
        # merge vsprops tool defaults; project attrs win, list attrs concatenate
        LIST_ATTRS = ("AdditionalIncludeDirectories", "PreprocessorDefinitions",
                      "AdditionalDependencies", "AdditionalLibraryDirectories",
                      "UndefinePreprocessorDefinitions", "IgnoreDefaultLibraryNames",
                      "AdditionalOptions")
        sheet_tools, usermacros, sheet_dirs = cfg_sheets.get(cfg.get("Name"), ({}, {}, {}))
        if sheet_tools:
            for tool in cfg.findall("Tool"):
                base = sheet_tools.get(tool.get("Name"))
                if base:
                    for k, v in base.items():
                        if k not in tool.attrib:
                            tool.set(k, v)
                        elif k in LIST_ATTRS and v and tool.attrib[k]:
                            if v not in tool.attrib[k]:
                                tool.attrib[k] = v + ";" + tool.attrib[k]
        ctype = CONFIG_TYPES.get(cfg.get("ConfigurationType"), "StaticLibrary")
        pg = el("PropertyGroup")
        pg.set("Condition", cfg_condition(cname, plat))
        outdir = cfg.get("OutputDirectory", sheet_dirs.get("OutputDirectory", "$(SolutionDir)$(ConfigurationName)"))
        intdir = cfg.get("IntermediateDirectory", sheet_dirs.get("IntermediateDirectory", cfg.get("Name")))
        pg.append(el("OutDir", sub_macros(outdir)))
        pg.append(el("IntDir", sub_macros(intdir)))
        pg.append(el("TargetName", "$(ProjectName)"))
        pg.append(el("LinkIncremental", "false"))
        root_out.append(pg)
        idg = el("ItemDefinitionGroup")
        for tool in cfg.findall("Tool"):
            name = tool.get("Name")
            tag = {
                "VCCLCompilerTool": "ClCompile",
                "VCLibrarianTool": "Lib",
                "VCLinkerTool": "Link",
                "VCMIDLTool": "Midl",
                "VCResourceCompilerTool": "ResourceCompile",
                "VCPreBuildEventTool": "PreBuildEvent",
                "VCPreLinkEventTool": "PreLinkEvent",
                "VCPostBuildEventTool": "PostBuildEvent",
            }.get(name)
            if tag:
                convert_tool(idg, tag, tool, cname, plat)
            elif name in ("VCCustomBuildTool",):
                note(f"{cname}|{plat}: project-level VCCustomBuildTool ignored")
        root_out.append(idg)


HDR_EXT = (".h", ".hpp", ".ipp", ".hh", ".hxx", ".inl", ".inc")
SRC_EXT = (".c", ".cpp", ".cxx", ".cc")


def convert_files(root_out, proj):
    files_el = proj.find("Files")
    if files_el is None:
        return
    compiles = {}   # path -> element
    includes = set()
    others = {}

    def walk(node):
        for child in node:
            if child.tag == "Filter":
                walk(child)
            elif child.tag == "File":
                path = child.get("RelativePath").replace("\\", "/")
                ext = os.path.splitext(path)[1].lower()
                per_file = {}
                for fc in child.findall("FileConfiguration"):
                    cname, plat = split_cfg(fc.get("Name"))
                    cond = cfg_condition(cname, plat)
                    entries = []
                    for tool in fc.findall("Tool"):
                        if tool.get("Name") == "VCCLCompilerTool":
                            meta = {}
                            excl = tool.get("ExcludedFromBuild")
                            if excl and excl.lower() == "true":
                                meta["ExcludedFromBuild"] = "true"
                            for k, v in tool.attrib.items():
                                if k in ("WholeProgramOptimization",):
                                    meta[k] = v.lower()
                            if meta:
                                entries.append((cond, meta))
                        elif tool.get("Name") == "VCCustomBuildTool":
                            meta = {}
                            if tool.get("CommandLine"):
                                meta["Command"] = sub_macros(tool.get("CommandLine"))
                            if tool.get("Outputs"):
                                meta["Outputs"] = sub_macros(tool.get("Outputs"))
                            if tool.get("Message"):
                                meta["Message"] = tool.get("Message")
                            if meta:
                                entries.append((cond, meta))
                        elif tool.get("Name") in ("VCLibrarianTool", "VCLinkerTool"):
                            pass
                        else:
                            note(f"file {path}: dropped per-file tool {tool.get('Name')}")
                    if entries:
                        per_file[cond] = meta if False else entries
                if ext in SRC_EXT:
                    item = compiles.get(path)
                    if item is None:
                        item = el("ClCompile", Include=path)
                        compiles[path] = item
                elif ext in HDR_EXT:
                    includes.add(path)
                    item = None
                else:
                    item = others.get(path)
                    if item is None:
                        item = el("None", Include=path)
                        others[path] = item
                if per_file and item is not None:
                    for cond, entries in per_file.items():
                        for cc, meta in entries:
                            child_el = el("_")  # placeholder replaced below
                    # attach per-config metadata as child elements
                    for cc, entries in per_file.items():
                        for _cond, meta in entries:
                            for mk, mv in meta.items():
                                m = el(mk, mv)
                                m.set("Condition", cc)
                                item.append(m)

    walk(files_el)
    if compiles:
        ig = el("ItemGroup")
        for it in compiles.values():
            ig.append(it)
        root_out.append(ig)
    if includes:
        ig = el("ItemGroup")
        for path in sorted(includes):
            ig.append(el("ClInclude", Include=path))
        root_out.append(ig)
    if others:
        ig = el("ItemGroup")
        for it in others.values():
            ig.append(it)
        root_out.append(ig)


def makefile_link_libs(proj_dir):
    """Lib names from the app's Linux Makefile MY_LIBS (the authoritative
    link set). Several VS2008 app projects under-list dependencies that
    only resolved through manual IDE project references (bots needs
    server.lib for the Singleton<ServerConfig> statics and client_lib.lib
    for ClientObjectBase; dbmgr needs entitydef/db_mysql).
    """
    mk = os.path.join(proj_dir, "Makefile")
    if not os.path.exists(mk):
        return []
    text = open(mk, "r", encoding="utf-8", errors="replace").read()
    m = re.search(r"^MY_LIBS\s*=(.*?)(?=^\S|\Z)", text, re.S | re.M)
    if not m:
        return []
    stop = {"MY_LIBS", "LIB", "MAKE"}
    seen, out = set(), []
    for tok in re.findall(r"[A-Za-z_][A-Za-z0-9_]*", m.group(1)):
        if tok in stop or tok in seen:
            continue
        seen.add(tok)
        out.append(tok)
    return out


def convert_project(vcproj_path, vcxproj_path):
    raw = open(vcproj_path, "rb").read()
    enc_m = re.match(r'<\?xml[^>]*encoding="([a-zA-Z0-9-]+)"', raw[:200].decode("ascii", "replace"))
    if enc_m:
        text = raw.decode(enc_m.group(1), "replace")
        text = re.sub(r'encoding="[a-zA-Z0-9-]+"', 'encoding="utf-8"', text, count=1)
    else:
        text = raw.decode("utf-8", "replace")
    proj = ET.fromstring(text)
    name = proj.get("Name")
    root_out = ET.Element("Project")
    root_out.set("DefaultTargets", "Build")
    root_out.set("ToolsVersion", "4.0")
    root_out.set("xmlns", "http://schemas.microsoft.com/developer/msbuild/2003")
    glob = el("PropertyGroup", Label="Globals")
    guid = proj.get("ProjectGUID")
    glob.append(el("ProjectGuid", guid))
    if proj.get("RootNamespace"):
        glob.append(el("RootNamespace", proj.get("RootNamespace")))
    else:
        glob.append(el("RootNamespace", name))
    root_out.append(glob)
    cfg_sheets = load_vsprops(vcproj_path, proj)
    convert_configurations(root_out, proj, cfg_sheets)
    convert_files(root_out, proj)
    root_out.append(el("Import", Project="$(VCTargetsPath)\\Microsoft.Cpp.targets"))
    ig = el("ImportGroup", Label="ExtensionTargets")
    root_out.append(ig)

    # VS2008 resolves $(ProjectName) to the solution-visible project name
    # (e.g. "resmgr"); MSBuild resolves it to the project FILE name
    # ("resmgr90" — kbengine appends "90" to its vcproj file names), which
    # renamed every output to <name>90.lib/.exe and broke the apps'
    # dependency lists (LNK1181 "resmgr.lib"). Substitute the literal with
    # the real name at generation time, like a devenv /upgrade does.
    for e in root_out.iter():
        if e.text and "$(ProjectName)" in e.text:
            e.text = e.text.replace("$(ProjectName)", name)
        for k, v in list(e.attrib.items()):
            if "$(ProjectName)" in v:
                e.set(k, v.replace("$(ProjectName)", name))

    # Applications: reorder every Link's dependency list to start with the
    # Linux Makefile's MY_LIBS (in Makefile order). Library search order
    # matters: bots links both client_lib (its clientapp.o defines
    # g_componentType etc.) and server (serverapp.o defines them too) —
    # client_lib first pulls clientapp.o and satisfies the globals, so
    # serverapp.o is never extracted (same as the Linux ld behavior).
    is_app = any(CONFIG_TYPES.get(c.get("ConfigurationType")) == "Application"
                 for c in proj.find("Configurations"))
    if is_app:
        extra = [t + ".lib" for t in makefile_link_libs(os.path.dirname(vcproj_path))]
        for e in root_out.iter():
            if e.tag == "Link" and "AdditionalDependencies" in e.attrib:
                cur = [t for t in e.get("AdditionalDependencies").split(";") if t]
                merged = list(dict.fromkeys(extra + cur))
                e.set("AdditionalDependencies", ";".join(merged))

    # OpenSSL's build compiles ~1600 files into ONE shared PDB
    # (libs\libeay32.pdb); the parallel MSBuild CL tasks hit PDB API
    # failures on it (C1090, error code 3). Embed debug info into the
    # objects (/Z7) instead of sharing a PDB.
    if name in ("libeay32", "ssleay32"):
        for e in root_out.iter():
            if e.tag == "ClCompile":
                e.set("DebugInformationFormat", "OldStyle")
                e.attrib.pop("ProgramDataBaseFileName", None)

    tree = ET.ElementTree(root_out)
    ET.indent(tree, space="  ")
    tree.write(vcxproj_path, encoding="utf-8", xml_declaration=True)
    return name


def drop_sln_project(text, name):
    """Remove a project block and every GlobalSection line naming its GUID."""
    m = re.search(
        r'Project\("\{8BC9CEB8-8B4A-11D0-8D11-00A0C91BC942\}"\)\s*=\s*"'
        + re.escape(name) + r'"[^\r\n]*\r?\n.*?^EndProject\r?\n',
        text, re.S | re.M)
    if not m:
        return text
    guid_m = re.search(
        r'= "' + re.escape(name) + r'", "[^"]*", "\{([0-9A-Fa-f-]+)\}"', text)
    text = text[:m.start()] + text[m.end():]
    if guid_m:
        guid = "{" + guid_m.group(1) + "}"
        text = re.sub(r"[^\r\n]*" + re.escape(guid) + r"[^\r\n]*\r?\n", "", text)
    return text


PROJ_TYPE_GUID = "{8BC9CEB8-8B4A-11D0-8D11-00A0C91BC942}"


def sln_entries(text):
    """(name, rel_path, UPPER-guid) for every project block in the solution."""
    out = []
    for m in re.finditer(
            r'Project\("\{8BC9CEB8-8B4A-11D0-8D11-00A0C91BC942\}"\)\s*=\s*'
            r'"([^"]+)",\s*"([^"]*)",\s*"\{([0-9A-Fa-f-]+)\}"', text):
        out.append((m.group(1), m.group(2), m.group(3).upper()))
    return out


def is_application_project(vcxproj_path):
    text = open(vcxproj_path, "r", encoding="utf-8", errors="replace").read()
    return "<ConfigurationType>Application</ConfigurationType>" in text


def add_project_dependencies(text, sln_dir):
    """Augment each Application project's sln-level dependencies with the
    library projects it names on its link line.

    The upstream kbengine_vs90.sln stores IDE references for the MY_LIBS
    list, but projects linked through explicit AdditionalDependencies only
    (libeay32.lib/ssleay32.lib from the vendored OpenSSL) have no sln
    edge. A cold parallel build then links apps before the OpenSSL
    archives exist (LNK1104 "cannot open libeay32.lib"). For every app we
    map each `.lib` basename on its link line to the project whose
    TargetName matches and add that GUID to its ProjectDependencies.
    """
    entries = sln_entries(text)
    target_guid = {}
    for name, rel, guid in entries:
        vc = os.path.join(sln_dir, rel.replace("\\", "/"))
        if not os.path.exists(vc):
            continue
        vt = re.search(r"<TargetName>([^<]+)</TargetName>", open(
            vc, "r", encoding="utf-8", errors="replace").read())
        if vt:
            target_guid.setdefault(vt.group(1), guid)

    block_re = re.compile(
        r'(Project\("\{8BC9CEB8-8B4A-11D0-8D11-00A0C91BC942\}"\)\s*=\s*'
        r'"([^"]+)",\s*"([^"]*)",\s*"\{([0-9A-Fa-f-]+)\}"\r?\n)'
        r'((?:(?!^EndProject).)*?)(^EndProject)', re.S | re.M)
    out = []
    pos = 0
    added = 0
    for m in block_re.finditer(text):
        name, rel, guid = m.group(2), m.group(3), m.group(4).upper()
        body = m.group(5)
        vc = os.path.join(sln_dir, rel.replace("\\", "/"))
        if not os.path.exists(vc) or not is_application_project(vc):
            continue
        link_names = set()
        # the converted projects carry AdditionalDependencies as a Link
        # ATTRIBUTE (not a child element)
        vc_text = open(vc, "r", encoding="utf-8", errors="replace").read()
        for libs in re.findall(r'AdditionalDependencies="([^"]*)"', vc_text):
            for tok in re.split(r"[;\s]+", libs):
                base = os.path.basename(tok)
                if base.endswith(".lib"):
                    link_names.add(base[:-4])
        need = {target_guid[n] for n in link_names if n in target_guid}
        # network.lib's websocket_protocol.cpp pulls libeay32/ssleay32 via
        # #pragma comment(lib, ...) — invisible on any vcxproj link line,
        # so every app that links network.lib needs the OpenSSL projects
        # as sln-level dependencies or a cold parallel build hits
        # LNK1104 "cannot open libeay32.lib"
        if "network" in link_names:
            for nm in ("libeay32", "ssleay32"):
                if nm in target_guid:
                    need.add(target_guid[nm])
        need.discard(guid)
        have = set(re.findall(r"\{([0-9A-Fa-f-]+)\} =", body))
        have = {g.upper() for g in have}
        missing = need - have
        if not missing:
            continue
        added += len(missing)
        add_lines = "".join(
            "\t\t{" + g + "} = {" + g + "}\r\n" for g in missing)
        if "ProjectSection(ProjectDependencies)" in body:
            new_body = body.replace(
                "\tEndProjectSection\r\n", add_lines + "\tEndProjectSection\r\n", 1)
            if new_body == body:  # section end spelled differently
                new_body = re.sub(
                    r"EndProjectSection", add_lines + "EndProjectSection",
                    body, count=1)
            body = new_body
        else:
            body = ("\tProjectSection(ProjectDependencies) = postProject\r\n"
                    + add_lines + "\tEndProjectSection\r\n" + body)
        out.append(text[pos:m.start()])
        out.append(m.group(1) + body + m.group(6))
        pos = m.end()
    out.append(text[pos:])
    print(f"sln: added {added} project dependency edges")
    return "".join(out)


def convert_sln(sln_path, out_path, skip=()):
    text = open(sln_path, "r", encoding="utf-8", errors="replace").read()
    for name in skip:
        text = drop_sln_project(text, name)
    text = text.replace(".vcproj", ".vcxproj")
    header_re = re.compile(r"Microsoft Visual Studio Solution File, Format Version [\d.]+[^\r\n]*")
    text = header_re.sub(
        "Microsoft Visual Studio Solution File, Format Version 12.00\r\n"
        "# Visual Studio Version 18", text, count=1)
    vis_re = re.compile(r"# Visual Studio [^\r\n]*")
    text = vis_re.sub("# Visual Studio Version 18", text, count=1)
    text = add_project_dependencies(text, os.path.dirname(os.path.abspath(sln_path)))
    open(out_path, "w", encoding="utf-8", newline="").write(text)
    return out_path


def main():
    sln = os.path.join(SRC, "kbengine_vs90.sln")
    proj_re = re.compile(r"^Project\(\"\{8BC9CEB8-8B4A-11D0-8D11-00A0C91BC942\}\"\)\s*=\s*\"([^\"]+)\""
                         r",\s*\"([^\"]+)\"", re.M)
    # guiconsole: MFC app (afxwin.h), not part of the server deliverable and
    # modern VS installs ship without MFC. log4cxx: the prebuilt 2013 lib
    # has a VS2008 ABI; nothing links it under NO_USE_LOG4CXX. client_lib
    # STAYS: the bots app derives from its ClientObjectBase and the VS2008
    # bots project links client_lib.lib.
    skip_projects = ("guiconsole", "log4cxx")
    sln_text = open(sln, encoding="utf-8", errors="replace").read()
    wanted = []
    for m in proj_re.finditer(sln_text):
        if m.group(1) in skip_projects:
            continue
        wanted.append((m.group(1), m.group(2).replace("\\", "/")))
    print(f"{len(wanted)} projects referenced by solution")
    done = []
    for name, rel in wanted:
        vcproj = os.path.join(SRC, rel)
        if not os.path.exists(vcproj):
            note(f"missing project file: {rel}")
            continue
        out = os.path.splitext(vcproj)[0] + ".vcxproj"
        convert_project(vcproj, out)
        done.append(rel)
    outsln = os.path.join(SRC, "kbengine_v18.sln")
    convert_sln(sln, outsln, skip=skip_projects)
    print(f"converted {len(done)} projects; solution -> {os.path.basename(outsln)}")
    if warnings_log:
        uniq = sorted(set(warnings_log))
        print(f"{len(uniq)} distinct notes (first 40):")
        for w in uniq[:40]:
            print("  -", w)


if __name__ == "__main__":
    main()
