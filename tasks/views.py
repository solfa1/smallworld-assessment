from celery.result import AsyncResult
from django.shortcuts import get_object_or_404
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import Task
from .serializers import ProcessSerializer
from .tasks import process_message


class ProcessView(APIView):
    def post(self, request):
        serializer = ProcessSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        result = process_message.delay(**serializer.validated_data)
        Task.objects.create(task_id=result.id, owner=request.user, **serializer.validated_data)
        return Response({"task_id": result.id}, status=status.HTTP_202_ACCEPTED)

class StatusView(APIView):
    def get(self, request, task_id):
        task = get_object_or_404(Task, task_id=task_id, owner=request.user)
        result = AsyncResult(task.task_id)
        body = {"task_id": task.task_id, "status": result.status}
        if result.successful():
            body["result"] = result.result
        return Response(body)