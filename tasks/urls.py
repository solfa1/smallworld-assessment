from django.urls import path
from rest_framework.authtoken.views import obtain_auth_token

from .views import ProcessView, StatusView

urlpatterns = [
    path("token/", obtain_auth_token),
    path("process/", ProcessView.as_view()),
    path("status/<str:task_id>/", StatusView.as_view()),
]