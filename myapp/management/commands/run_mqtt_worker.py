from django.core.management.base import BaseCommand

from myapp.mqtt import MQTTListener


class Command(BaseCommand):
    help = "Run the SmartFarm MQTT subscriber worker"

    def handle(self, *args, **options):
        self.stdout.write(self.style.SUCCESS("Starting SmartFarm MQTT worker..."))
        MQTTListener().serve_forever()
