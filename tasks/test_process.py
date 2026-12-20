from unittest.mock import patch

import pytest
from django.contrib.auth import get_user_model
from rest_framework.test import APIClient

from .models import Task

pytestmark = pytest.mark.django_db


@pytest.fixture
def user():
    return get_user_model().objects.create_user("tester", password="pass-12345")


@pytest.fixture
def api(user):
    client = APIClient()
    client.force_authenticate(user)
    return client


def test_anonymous_request_is_rejected():
    response = APIClient().post("/api/process/", {"email": "a@b.com", "message": "hi"})
    assert response.status_code == 401


def test_invalid_email_is_rejected(api):
    response = api.post("/api/process/", {"email": "not-an-email", "message": "hi"})
    assert response.status_code == 400
    assert "email" in response.data


def test_missing_message_is_rejected(api):
    response = api.post("/api/process/", {"email": "a@b.com"})
    assert response.status_code == 400
    assert "message" in response.data


@patch("tasks.views.process_message.delay")
def test_valid_submission_queues_task_for_the_user(delay, api, user):
    delay.return_value.id = "abc123"
    response = api.post("/api/process/", {"email": "a@b.com", "message": "hello"})
    assert response.status_code == 202
    assert response.data["task_id"] == "abc123"
    assert Task.objects.get(task_id="abc123").owner == user