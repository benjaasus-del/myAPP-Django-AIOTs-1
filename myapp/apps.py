import os
from django.apps import AppConfig


class MyappConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'myapp'

    def ready(self):
        """เรียก ready เมื่อ Django boot เสร็จ"""
        from django.conf import settings

        if settings.MQTT_AUTO_START:
            # Import ที่นี่เพื่อหลีก circular import
            from .mqtt import start_mqtt_listener
            start_mqtt_listener()
import sys

from django.apps import AppConfig
from django.conf import settings


class MyappConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'myapp'

    def ready(self):
        if not getattr(settings, "MQTT_AUTO_START", False):
            return

        blocked_commands = {
            "makemigrations",
            "migrate",
            "collectstatic",
            "shell",
            "dbshell",
            "test",
            "createsuperuser",
            "run_mqtt_worker",
        }
        if any(command in sys.argv for command in blocked_commands):
            return

        if "runserver" in sys.argv and os.environ.get("RUN_MAIN") != "true":
            return

        from .mqtt import start_mqtt_listener

        start_mqtt_listener()
