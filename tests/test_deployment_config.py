from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

def test_container_runs_the_current_root_api():
    docker = (ROOT/'Dockerfile').read_text()
    assert 'COPY api /app/api' in docker
    assert 'COPY app /app' not in docker
    assert 'api.main:app' in docker
    assert '/warisan_pipeline\n' not in (ROOT/'.dockerignore').read_text()
    requirements = (ROOT/'requirements.txt').read_text()
    assert '-r deploy/requirements-api.txt' in requirements
    assert (ROOT/'deploy/requirements-api.txt').exists()

def test_production_compose_keeps_model_private_and_requires_secrets():
    compose = (ROOT/'docker-compose.yml').read_text()
    assert '127.0.0.1:8501:8501' in compose
    assert 'GATEWAY_TOKEN:?' in compose
    assert 'VLLM_API_KEY:?' in compose
    assert '/models/qwen_dbp_v3/adapter' in compose

def test_native_manager_does_not_kill_unrelated_gpu_workers():
    manager = (ROOT/'deploy/warisan_ctl.sh').read_text()
    assert "pkill -u" not in manager
    assert 'export REQUIRE_GATEWAY_TOKEN=true' in manager
    assert 'export WEB_AUTO_INDEX=false' in manager
