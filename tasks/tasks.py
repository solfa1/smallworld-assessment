import time
from celery import shared_task


@shared_task
def process_message(email, message):
    time.sleep(5)
    return {"email": email, "length": len(message)}