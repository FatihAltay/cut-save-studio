"""Private CI evidence; never promotes an installer or claims clean-PC acceptance."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import time
from PyInstaller.archive.readers import ZlibArchiveReader

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from app_version import VERSION

def main():
    if os.environ.get("GITHUB_ACTIONS") != "true" or sys.platform != "win32":
        raise SystemExit("Run only on the disposable Windows Actions candidate job")
    ci = ROOT / "development/build/ci"
    out = ci / "release-checks"
    out.mkdir(parents=True, exist_ok=False)
    bundle = ci / "onedir/CutSaveStudio"
    exe = bundle / "CutSaveStudio.exe"
    internal = bundle / "_internal"
    pyzs = list((ROOT / "development/build").glob("*/work/CutSaveStudio/PYZ-00.pyz"))
    if len(pyzs) != 1:
        raise RuntimeError("Expected exactly one candidate PYZ")
    modules = set(ZlibArchiveReader(str(pyzs[0])).toc)
    required = {"portable_project", "native_project_render", "native_project_handoff",
                "modern_workspace", "web.photo_sequence",
                "image_convert", "web.media", "native_drop", "package_drop_diagnostics",
                "desktop_quota", "channel_local", "conversion_matrix", "conversion_capabilities", "desktop_conversion_filter", "desktop_design_preview", "desktop_app"}
    required.update({"desktop_audio_tracks", "desktop_clip_links", "edit_cadence",
                     "edit_icons", "modern_brand_header", "sequence_timeline"})
    missing = sorted(required - modules)
    assets = ["assets/shared/brand_palette.json", "assets/shared/channel_copy.json",
              "assets/shared/audio_target_policy.json", "assets/preview-fonts/SourceSans3-Regular.ttf"]
    absent = [p for p in assets if not (internal / p).is_file()]
    for pattern in ('win32crypt.pyd', 'pywintypes*.dll'):
        if len(list(internal.rglob(pattern))) != 1:
            absent.append(pattern)
    rows = [{"name": "packaged_modules_assets", "status": "FAIL" if missing or absent else "PASS",
             "missing_modules": missing, "missing_assets": absent}]
    env = {**os.environ, "PATH": str(internal / "bin") + os.pathsep + os.environ["PATH"],
           "PYTHON_VLC_LIB_PATH": str(internal / "vlc/libvlc.dll"),
           "PYTHON_VLC_MODULE_PATH": str(internal / "vlc"),
           "VLC_PLUGIN_PATH": str(internal / "vlc/plugins"),
           "SCS_DENO_PATH": str(internal / "bin/deno.exe"),
           "PYTHONUTF8": "1"}
    def run(name, command, seconds, child_env=None, evidence=None, validate=None):
        started = time.monotonic()
        try:
            result = subprocess.run(command, cwd=ROOT, env=child_env or env,
                                    stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                    timeout=seconds)
            (out / (name + ".log")).write_bytes(result.stdout)
            okay = result.returncode == 0 and (evidence is None or evidence.is_file())
            row = {"name": name, "status": "PASS" if okay else "FAIL",
                   "exit_code": result.returncode, "seconds": round(time.monotonic()-started, 2)}
            if evidence and evidence.is_file():
                row["evidence"] = json.loads(evidence.read_text(encoding="utf-8-sig"))
            if validate is not None:
                valid = validate(row.get("evidence", {})) is True
                row["semantic_evidence_valid"] = valid
                if not valid:
                    row["status"] = "FAIL"
            if evidence:
                for failure in (evidence.parent / "failure.json", evidence.with_suffix(".error.json")):
                    if failure.is_file():
                        row["failure"] = json.loads(failure.read_text(encoding="utf-8-sig"))
            rows.append(row)
        except subprocess.TimeoutExpired as error:
            (out / (name + ".log")).write_bytes(error.stdout or b'')
            rows.append({"name": name, "status": "FAIL", "error": repr(error),
                         "partial_log": name + ".log"})
        except Exception as error:
            rows.append({"name": name, "status": "FAIL", "error": repr(error)})
        print(json.dumps(rows[-1]), flush=True)
    for name in ("portable_project", "native_account_policy", "desktop_diagnostic_errors", "desktop_session", "native_file_drop", "native_drop_workspaces", "monthly_native_ui", "desktop_monthly", "source_target_matrix", "desktop_scroll_stability", "youtube_download_refresh"):
        run("source_" + name, [sys.executable, str(ROOT / "development" / ("test_" + name + ".py"))], 240)
    isolated = {**env, "PATH": os.environ["SystemRoot"] + "\\System32;" + os.environ["SystemRoot"]}
    for name in ("source", "resize", "layer", "drop", "quota", "scroll"):
        target = ci / ("frozen-" + name)
        run("frozen_" + name, [str(exe), "--scs-" + name + "-check", str(target)], 240,
            isolated, target / "results.json", validate=lambda data, check=name: data.get('status') == 'PASS'
            and (check not in ('layer', 'drop') or data.get('retired_editor_unreachable') is True))
    run("license_inventory", [sys.executable, str(ROOT / "development/audit_release_licenses.py"),
        "--bundle", str(bundle), "--pyz", str(pyzs[0]), "--output", str(ci / "license-audit")], 120,
        evidence=ci / "license-audit/inventory.json")
    manifest = json.loads((ci / "candidate/release-manifest.json").read_text())
    artifact = manifest["artifacts"][0]
    installer = ci / "candidate" / artifact["filename"]
    actual_hash = hashlib.file_digest(installer.open("rb"), "sha256").hexdigest()
    actual_size = installer.stat().st_size
    exact = artifact["version"] == VERSION and artifact["sha256"] == actual_hash and artifact["size_bytes"] == actual_size
    rows.append({"name": "installer_manifest", "status": "PASS" if exact else "FAIL",
                 "sha256": actual_hash, "size_bytes": actual_size, "version": VERSION})
    try:
        # Exercise only this run's generated setup and disposable data. This is not
        # a clean-host or interactive Windows/SmartScreen acceptance claim.
        if exact:
            install = ci / "installed-test/application"
            project = ci / "installed-test/outside-project.txt"
            project.parent.mkdir(parents=True, exist_ok=False)
            project.write_bytes(b"Disposable project must survive uninstall.\n")
            project_hash = hashlib.sha256(project.read_bytes()).hexdigest()
            install_result = subprocess.run([str(installer), "/S", "/D=" + str(install)],
                                            cwd=ci, env=env, timeout=180)
            installed_exe = install / "CutSaveStudio.exe"
            installed_ok = install_result.returncode == 0 and installed_exe.is_file()
            rows.append({"name": "installer_install", "status": "PASS" if installed_ok else "FAIL",
                         "exit_code": install_result.returncode})
            if installed_ok:
                owned_paths = [install / path.relative_to(bundle)
                               for path in bundle.rglob('*') if path.is_file()]
                owned_paths.append(install / 'Uninstall.exe')
                unowned = install / "disposable-user-note.txt"
                unowned.write_bytes(b"This file is not owned by the installer.\n")
                unowned_hash = hashlib.sha256(unowned.read_bytes()).hexdigest()
                run("installed_runtime", [str(installed_exe), "--scs-runtime-check",
                    str(ci / "installed-runtime.json")], 120, isolated, ci / "installed-runtime.json",
                    validate=lambda data: data.get('version') == VERSION and data.get('frozen') is True
                    and data.get('deno_ejs_ready') is True and data.get('dpapi_roundtrip') is True)
                run("installed_media", [str(installed_exe), "--scs-media-check",
                    str(ci / "installed-media")], 180, isolated, ci / "installed-media/results.json")
                # NSIS starts a temporary child uninstaller. Wait for removal of the
                # owned executable rather than mistaking the launcher exit for completion.
                uninstaller = install / "Uninstall.exe"
                uninstall_result = subprocess.run([str(uninstaller), "/S"], cwd=ci,
                                                  env=env, timeout=120)
                deadline = time.monotonic() + 60
                import winreg
                key = "Software\\Microsoft\\Windows\\CurrentVersion\\Uninstall\\CutSaveStudio-" + VERSION
                start_menu = (Path(os.environ['APPDATA']) / 'Microsoft/Windows/Start Menu/Programs'
                              / ('Cut Save Studio ' + VERSION))
                shortcut = start_menu / 'Cut Save Studio.lnk'
                while True:
                    try:
                        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, key):
                            registry_removed = False
                    except FileNotFoundError:
                        registry_removed = True
                    remaining_owned = [str(p.relative_to(install)) for p in owned_paths if p.exists()]
                    shortcuts_removed = not shortcut.exists() and not start_menu.exists()
                    if not remaining_owned and registry_removed and shortcuts_removed:
                        break
                    if time.monotonic() >= deadline:
                        break
                    time.sleep(.25)
                markers_unchanged = (project.is_file() and unowned.is_file()
                    and hashlib.sha256(project.read_bytes()).hexdigest() == project_hash
                    and hashlib.sha256(unowned.read_bytes()).hexdigest() == unowned_hash)
                removed = not remaining_owned
                rows.append({"name": "installer_uninstall", "status": "PASS" if
                             uninstall_result.returncode == 0 and removed and registry_removed and shortcuts_removed and markers_unchanged else "FAIL",
                             "exit_code": uninstall_result.returncode, "owned_files_removed": removed, "remaining_owned_files": remaining_owned,
                             "start_menu_shortcuts_removed": shortcuts_removed,
                             "uninstall_registration_removed": registry_removed,
                             "outside_project_and_unowned_inside_file_unchanged": markers_unchanged})
    except Exception as error:
        rows.append({"name": "installer_roundtrip", "status": "FAIL", "error": repr(error)})
    report = {"source_commit": os.environ["GITHUB_SHA"], "version": VERSION,
              "status": "PASS" if all(r["status"] == "PASS" for r in rows) else "FAIL",
              "checks": rows, "clean_system_acceptance": "NOT_TESTED",
              "real_google_account_acceptance": "NOT_TESTED", "human_audio_gui_acceptance": "NOT_TESTED",
              "license_closure": "REVIEW_REQUIRED", "signing": "UNSIGNED",
              "publication": "NOT_PUBLISHED"}
    (out / "summary.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps({k:v for k,v in report.items() if k != "checks"}), flush=True)
    if report["status"] != "PASS":
        raise SystemExit("Candidate checks failed; retain evidence and do not publish")

if __name__ == "__main__":
    main()
