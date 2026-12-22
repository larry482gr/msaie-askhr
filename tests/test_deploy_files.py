"""Guards for the deployment files: no secrets in the repo, deploys only after validation (SRS 14.5, 14.7)."""
import re
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
RENDER = yaml.safe_load((ROOT / "render.yaml").read_text(encoding="utf-8"))
CI = yaml.safe_load((ROOT / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8"))
SERVICE = RENDER["services"][0]


def test_render_blueprint_is_a_single_free_service_with_a_health_check():
    assert len(RENDER["services"]) == 1
    assert SERVICE["type"] == "web" and SERVICE["plan"] == "free" and SERVICE["healthCheckPath"] == "/health"
    assert "--workers 1" in SERVICE["startCommand"] and "wsgi:app" in SERVICE["startCommand"] and "$PORT" in SERVICE["startCommand"]


def test_render_builds_the_index_and_deploys_only_from_ci():
    assert SERVICE["autoDeploy"] is False
    build = SERVICE["buildCommand"]
    assert build.index("whl/cpu") < build.index("requirements.txt") < build.index("build_index.py")


def test_render_secrets_are_not_stored_in_the_file():
    env = {e["key"]: e for e in SERVICE["envVars"]}
    for key in ("OPENROUTER_API_KEY", "OPENROUTER_MODEL"):
        assert env[key].get("sync") is False and "value" not in env[key]
    text = (ROOT / "render.yaml").read_text(encoding="utf-8")
    assert not re.search(r"sk-[A-Za-z0-9_-]{10,}", text)


def test_ci_runs_every_required_check_on_every_push_and_pull_request():
    triggers = CI.get("on", CI.get(True))
    assert "push" in triggers and "pull_request" in triggers
    steps = " ".join(str(s.get("run", "")) + str(s.get("name", "")) for s in CI["jobs"]["validate"]["steps"])
    for needle in ("pip install -r requirements.txt", "compileall", "pytest", "scripts/build_index.py", "scripts/smoke.py"):
        assert needle in steps


def test_deploy_needs_validation_and_runs_only_on_main():
    deploy = CI["jobs"]["deploy"]
    assert deploy["needs"] == "validate"
    assert "refs/heads/main" in deploy["if"] and "push" in deploy["if"]
    assert CI["permissions"] == {"contents": "read"}


def test_ci_never_receives_the_llm_key():
    assert "OPENROUTER_API_KEY" not in (ROOT / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8")


def test_gitignore_keeps_secrets_and_generated_data_out():
    lines = (ROOT / ".gitignore").read_text(encoding="utf-8").split()
    for must in (".env", ".chroma/", ".hf_cache/", ".onnx_cache/", "venv/"):
        assert must in lines
    assert "!.env.example" in lines
    assert "hr_policies/" not in lines and "mock_data/" not in lines


def test_gunicorn_builds_the_app_in_the_worker_not_the_master():
    conf = (ROOT / "gunicorn.conf.py").read_text(encoding="utf-8")
    assert "def post_fork" in conf and ".start()" in conf
    assert "--preload" not in SERVICE["startCommand"]
    wsgi = (ROOT / "wsgi.py").read_text(encoding="utf-8")
    assert "app = ProcessApp(create_app)" in wsgi and "app = create_app()" not in wsgi
