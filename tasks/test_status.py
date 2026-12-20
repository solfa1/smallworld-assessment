from unittest.mock import patch

import pytest
from django.contrib.auth import get_user_model
from rest_framework.test import APIClient

from .models import Task

pytestmark = pytest.mark.django_db


def make_client(username):
    user = get_user_model().objects.create_user(username, password="pass-12345")
    client = APIClient()
    client.force_authenticate(user)
    return client, user


@pytest.fixture
def owner_client():
    client, user = make_client("owner")
    Task.objects.create(task_id="abc123", owner=user, email="a@b.com", message="hello")
    return client


@patch("tasks.views.AsyncResult")
def test_owner_can_see_own_task(async_result, owner_client):
    async_result.return_value.status = "SUCCESS"
    async_result.return_value.successful.return_value = True
    async_result.return_value.result = {"email": "a@b.com", "length": 5}
    response = owner_client.get("/api/status/abc123/")
    assert response.status_code == 200
    assert response.data["status"] == "SUCCESS"
    assert response.data["result"]["length"] == 5


@patch("tasks.views.AsyncResult")
def test_other_user_cannot_see_task(async_result, owner_client):
    intruder, _ = make_client("intruder")
    response = intruder.get("/api/status/abc123/")
    assert response.status_code == 404
    async_result.assert_not_called()


def test_anonymous_cannot_see_task():
    assert APIClient().get("/api/status/abc123/").status_code == 401


def test_unknown_task_returns_404(owner_client):
    assert owner_client.get("/api/status/nope/").status_code == 404