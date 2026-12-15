"""Lance les quatre processus SpeedWordGame et transmet leurs journaux."""
import argparse
from pathlib import Path
import subprocess
import sys
import tempfile
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from speedwordgame.runtime import network_device, network_options, stop_request

MODULES = ("game_manager", "typing_agent", "bot_agent", "display_agent")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    network_options(parser)
    parser.add_argument("--headless", action="store_true", help="lancer sans le panneau de saisie")
    parser.add_argument("--stop-file", type=Path, help=argparse.SUPPRESS)
    args = parser.parse_args()
    import ingescape as igs

    device = network_device(igs, parser, args)
    if device is None:
        return 0

    processes = {}
    with stop_request(args.stop_file) as should_stop, tempfile.TemporaryDirectory(prefix="speedwordgame-") as directory:
        stop_file = Path(directory) / "stop"
        try:
            for module in MODULES:
                if should_stop():
                    return 0
                command = [
                    sys.executable, "-X", "utf8", "-u", "-m", f"agents.{module}", "--device", device,
                    "--port", str(args.port), "--stop-file", str(stop_file),
                ]
                if module == "typing_agent" and not args.headless:
                    command.append("--input-panel")
                processes[module] = subprocess.Popen(command, cwd=ROOT)
            while not should_stop():
                for module, process in processes.items():
                    status = process.poll()
                    if status is not None:
                        if should_stop() or (status == 0 and module == "typing_agent" and not args.headless):
                            return 0
                        print(f"{module} s'est arrêté (code {status}).", file=sys.stderr)
                        return status if status > 0 else 1
                time.sleep(0.15)
            return 0
        except OSError as error:
            print(error, file=sys.stderr)
            return 1
        finally:
            stop_file.touch()
            for process in processes.values():
                try:
                    process.wait(timeout=4)
                except subprocess.TimeoutExpired:
                    process.terminate()
                    try:
                        process.wait(timeout=4)
                    except subprocess.TimeoutExpired:
                        process.kill()
                        process.wait()


if __name__ == "__main__":
    raise SystemExit(main())
