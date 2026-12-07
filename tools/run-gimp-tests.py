"""Run integration checks in a separate GIMP profile, leaving the user's profile untouched."""

import argparse
import os
import shutil
import subprocess
import sys
from pathlib import Path


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--gimp", help="Path to a GIMP 3 console executable")
    parser.add_argument("--plugins", type=Path, help="Extracted release directory to test")
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[1]
    executable = args.gimp or shutil.which("gimp-console-3.0") or shutil.which("gimp-console-3.2")
    if not executable and os.name == "nt":
        candidates = sorted(
            Path(os.environ.get("ProgramFiles", "C:/Program Files")).glob(
                "GIMP*/bin/gimp-console-3.*.exe"
            )
        )
        executable = str(candidates[-1]) if candidates else None
    if not executable:
        parser.error("GIMP 3 が見つかりません。--gimp で実行ファイルを指定してください。")
    profile = root / ".artifacts" / "gimp-profile"
    profile.mkdir(parents=True, exist_ok=True)
    # GIMP watches entry-point mtimes, but helper modules also change during development.
    (profile / "pluginrc").unlink(missing_ok=True)
    (profile / "theme.css").write_text("/* Isolated test profile. */\n", encoding="utf-8")
    plugins = (args.plugins or root / "plug-ins").resolve()
    for plugin in ("serif-dialogue", "serif-text-outline"):
        if not (plugins / plugin / f"{plugin}.py").is_file():
            parser.error(f"Missing plug-in entry point: {plugins / plugin}")
    plugin_path = "${gimp_plug_in_dir}/plug-ins" + os.pathsep + plugins.as_posix()
    gimprc = profile / "gimprc"
    gimprc.write_text(f'(plug-in-path "{plugin_path}")\n', encoding="utf-8")
    env = os.environ.copy()
    env["GIMP3_DIRECTORY"] = str(profile)
    env["SERIF_TEST_ROOT"] = str(root)
    env["SERIF_PLUGIN_ROOT"] = str(plugins)
    script = root / "tests" / "gimp_integration.py"
    command = (
        f"exec(compile(open({str(script)!r}, encoding='utf-8').read(), {str(script)!r}, 'exec'))"
    )
    result = subprocess.run(
        [
            executable,
            "--new-instance",
            "--no-splash",
            "--console-messages",
            "--stack-trace-mode=never",
            f"--gimprc={gimprc}",
            "--batch-interpreter=python-fu-eval",
            "--batch",
            command,
            "--quit",
        ],
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        encoding="utf-8",
        errors="replace",
        timeout=180,
        check=False,
    )
    output = result.stdout
    log = root / ".artifacts" / "gimp-tests.log"
    log.write_text(output, encoding="utf-8")
    print(output)
    return 0 if result.returncode == 0 and "SERIF_INTEGRATION_OK" in output else 1


if __name__ == "__main__":
    sys.exit(main())
