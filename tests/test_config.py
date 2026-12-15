from datetime import date

import pytest

from rag.config import ConfigError, Settings


def test_defaults():
    s = Settings.from_env(env={})
    assert (s.chunking_strategy, s.chunk_size, s.chunk_overlap, s.top_k) == ("section", 800, 100, 6)
    assert s.embedding_model == "sentence-transformers/all-MiniLM-L6-v2"
    assert s.simulation_date == date(2026, 11, 1)
    assert s.min_score == 0.30
    assert s.collection == "hr_policies_section_800_100"
    assert s.policy_dir.name == "hr_policies" and s.chroma_dir.name == ".chroma"


def test_environment_and_overrides():
    s = Settings.from_env(env={"CHUNK_SIZE": "500", "TOP_K": "6", "SIMULATION_DATE": "2026-12-01"}, chunking_strategy="plain")
    assert (s.chunk_size, s.top_k, s.chunking_strategy) == (500, 6, "plain")
    assert s.simulation_date == date(2026, 12, 1)
    assert s.collection == "hr_policies_plain_500_100"      # ablations get their own collection


def test_none_overrides_are_ignored():
    assert Settings.from_env(env={"CHUNK_SIZE": "300"}, chunk_size=None).chunk_size == 300


@pytest.mark.parametrize(
    "env",
    [
        {"CHUNK_SIZE": "abc"},
        {"CHUNK_SIZE": "100", "CHUNK_OVERLAP": "100"},
        {"TOP_K": "0"},
        {"TOP_K": "99"},
        {"MIN_SCORE": "1.5"},
        {"CHUNKING_STRATEGY": "semantic"},
        {"EMBEDDER": "openai"},
        {"SIMULATION_DATE": "01/11/2026"},
    ],
)
def test_invalid_values_raise_config_error(env):
    with pytest.raises(ConfigError):
        Settings.from_env(env=env)


def test_api_key_is_never_in_the_repr():
    s = Settings.from_env(env={"OPENROUTER_API_KEY": "sk-secret-123"})
    assert s.openrouter_api_key == "sk-secret-123"
    assert "sk-secret-123" not in repr(s) and "sk-secret-123" not in str(s)
