"""Living Pen preflight. Host verification is an agent attestation, not network discovery."""
import json
import sys
from pathlib import Path
from . import bootstrap, workforce_catalog

QUESTION = "هل أنت موصل بالكمبيوتر دلوقتي؟"
PROFILES = {
    "drawing": ("core", "vector"),
    "animation": ("core", "motion", "physics"),
    "video": ("core", "motion", "video", "vector", "physics"),
}

def existing_environments(home=None):
    """Read-only candidates; never execute a discovered interpreter automatically."""
    home = Path.home() if home is None else Path(home)
    root = home / "dragon-tools" / "living-pen-lab" / ".venv"
    paths = (root / "Scripts" / "python.exe", root / "bin" / "python")
    return [{"interpreter": str(p), "status": "candidate_not_tested"}
            for p in paths if p.is_file() and (root / "pyvenv.cfg").is_file()]


def existing_native_profiles(home=None):
    """Known isolated locations only; presence is not runtime qualification."""
    home = Path.home() if home is None else Path(home)
    root = home / "dragon-tools" / "living-pen-lab" / "runtime-profiles"
    specs = {
        "nadesiko": ("nadesiko-3.8.12", ("node_modules/nadesiko3/src/cnako3.mjs", "package-lock.json")),
        "tonyu": ("tonyu2-37555ff", ("index.js", "package-lock.json", "node_modules")),
    }
    result = {}
    for name, (folder, entries) in specs.items():
        directory = root / folder
        if all((directory / entry).exists() for entry in entries):
            result[name] = {"directory": str(directory), "status": "candidate_not_tested"}
    return result


def plan(task, connection="unknown", host_verified=False,
         nadesiko_dir=None, tonyu_dir=None):
    if task not in PROFILES or connection not in ("unknown", "yes", "no"):
        raise ValueError("unknown task or connection choice")
    base = dict(schema="living-pen.device-preflight.v1", task=task,
                connection=connection, installation_performed=False)
    if connection == "unknown":
        return dict(base, status="needs_input", question_ar=QUESTION)
    if connection == "yes" and not host_verified:
        return dict(base, status="host_unverified",
                    next_step="Verify the authorized owner computer with a live connector or local terminal; do not probe the sandbox as the owner PC.")
    if connection == "no":
        return dict(base, status="fallback", host="not_owner_pc",
                    profiles=["core"], next_step="Use available local/sandbox native paths; report limitations. Do not access owner PC.")
    profiles = {p: bootstrap.report(p) for p in PROFILES[task]}
    installed = existing_native_profiles()
    nadesiko_dir = nadesiko_dir or installed.get('nadesiko', {}).get('directory')
    tonyu_dir = tonyu_dir or installed.get('tonyu', {}).get('directory')
    workers = workforce_catalog.inventory(nadesiko_dir, tonyu_dir)
    candidates = [r for r in workers["entries"] if r["status"] != "research-only"]
    missing = sorted({bootstrap.PACKAGES[n] for p in profiles.values()
                      for n,v in p["modules"].items() if v == "missing"})
    return dict(base, status="inventory_only", host="agent_attested_owner_pc",
                profiles=profiles, native_candidates=candidates,
                research_inventory=workers,
                missing_wheel_candidates=missing,
                current_isolated=sys.prefix != sys.base_prefix,
                existing_environment_candidates=existing_environments(),
                existing_native_profile_candidates=installed,
                effective_native_profiles={"nadesiko": nadesiko_dir, "tonyu": tonyu_dir},
                next_step="Before installing, review any existing_environment_candidates, verify the intended interpreter and repeat the preflight using it. Select only task-relevant profiles and adapters; obtain required install approval; run bootstrap in an isolated environment and re-probe; smoke-test selected native workers before rendering.",
                warning="Host verification flag is an attestation; PATH presence is not successful execution. No install, network connection or rendering performed.")

def register(actions):
    p = actions.add_parser("device-preflight", help="owner PC choice and advanced worker inventory")
    p.add_argument("--task", required=True, choices=tuple(PROFILES))
    p.add_argument("--connection", choices=("unknown", "yes", "no"), default="unknown")
    p.add_argument("--verified-owner-host", action="store_true",
                   help="attest an already independently verified owner host, not a connection test")
    p.add_argument("--nadesiko-dir")
    p.add_argument("--tonyu-dir")
    def handle(args):
        result = plan(args.task, args.connection, args.verified_owner_host,
                      args.nadesiko_dir, args.tonyu_dir)
        print(json.dumps(result, ensure_ascii=False))
        return {"needs_input": 6, "host_unverified": 4}.get(result["status"], 0)
    p.set_defaults(ext_func=handle)
