from django.db import migrations, models
import django.db.models.deletion
import django.utils.timezone


class Migration(migrations.Migration):
    initial = True

    dependencies = []

    operations = [
        migrations.CreateModel(
            name="Board",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("board_id", models.CharField(max_length=64, unique=True)),
                ("name", models.CharField(blank=True, max_length=128)),
                ("firmware", models.CharField(blank=True, max_length=32)),
                ("ip_address", models.GenericIPAddressField(blank=True, null=True)),
                ("is_online", models.BooleanField(default=False)),
                ("last_seen", models.DateTimeField(blank=True, null=True)),
                ("uptime", models.PositiveIntegerField(default=0)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
            ],
            options={"ordering": ["board_id"]},
        ),
        migrations.CreateModel(
            name="RelayCommand",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("sent_at", models.DateTimeField(auto_now_add=True)),
                (
                    "command",
                    models.CharField(
                        choices=[
                            ("relay_control", "Relay Control"),
                            ("reboot", "Reboot"),
                            ("ping", "Ping"),
                        ],
                        max_length=32,
                    ),
                ),
                ("payload", models.JSONField()),
                ("sent_by", models.CharField(blank=True, max_length=128)),
                (
                    "board",
                    models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="relay_commands", to="myapp.board"),
                ),
            ],
            options={"ordering": ["-sent_at"]},
        ),
        migrations.CreateModel(
            name="TelemetryLog",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("received_at", models.DateTimeField(db_index=True, default=django.utils.timezone.now)),
                ("water_temp", models.FloatField(blank=True, null=True)),
                ("air_temp", models.FloatField(blank=True, null=True)),
                ("air_humidity", models.FloatField(blank=True, null=True)),
                ("rssi", models.IntegerField(blank=True, null=True)),
                ("relay1_pump", models.BooleanField(default=False)),
                ("relay2_fan", models.BooleanField(default=False)),
                ("relay3_heater", models.BooleanField(default=False)),
                (
                    "board",
                    models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="telemetry_logs", to="myapp.board"),
                ),
            ],
            options={"ordering": ["-received_at"]},
        ),
        migrations.AddIndex(
            model_name="telemetrylog",
            index=models.Index(fields=["board", "-received_at"], name="myapp_telem_board_i_4010cb_idx"),
        ),
    ]
