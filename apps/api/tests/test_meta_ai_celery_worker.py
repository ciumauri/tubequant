"""Celery Meta AI: registo de tarefas e enqueue (sem broker)."""

from __future__ import annotations


def test_meta_ai_celery_tasks_registered():
    from app.integrations.meta_ai_playwright import celery_worker as cw

    assert cw.META_AI_QUEUE == "meta_ai"
    assert "tubequant.meta_ai.generate_image" in cw.celery_app.tasks
    assert "tubequant.meta_ai.generate_video" in cw.celery_app.tasks
    assert "tubequant.meta_ai.generate_scene" in cw.celery_app.tasks


def test_enqueue_meta_ai_generate_image_delegates(monkeypatch):
    class _Fake:
        def __init__(self) -> None:
            self.kwargs: dict | None = None

        def delay(self, **kwargs):
            self.kwargs = kwargs
            return "async-result-id"

    fake = _Fake()
    monkeypatch.setattr(
        "app.integrations.meta_ai_playwright.celery_worker.meta_ai_generate_image_task",
        fake,
    )
    from app.integrations.meta_ai_playwright.enqueue import enqueue_meta_ai_generate_image

    rid = enqueue_meta_ai_generate_image(prompt="olá", user_id="42", aspect_ratio="16:9")
    assert rid == "async-result-id"
    assert fake.kwargs == {
        "prompt": "olá",
        "user_id": "42",
        "aspect_ratio": "16:9",
        "project_id": None,
        "timeout_s": 480.0,
        "reference_paths": None,
    }


def test_enqueue_meta_ai_generate_video_delegates(monkeypatch):
    class _Fake:
        def __init__(self) -> None:
            self.kwargs: dict | None = None

        def delay(self, **kwargs):
            self.kwargs = kwargs
            return "vid-job"

    fake = _Fake()
    monkeypatch.setattr(
        "app.integrations.meta_ai_playwright.celery_worker.meta_ai_generate_video_task",
        fake,
    )
    from app.integrations.meta_ai_playwright.enqueue import enqueue_meta_ai_generate_video

    assert enqueue_meta_ai_generate_video(prompt="clip", user_id="1") == "vid-job"
    assert fake.kwargs["prompt"] == "clip"
    assert fake.kwargs["timeout_s"] == 600.0
