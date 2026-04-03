import json
import logging
from django.http import JsonResponse
from django.views.decorators.http import require_http_methods
from django.views.decorators.csrf import csrf_exempt
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework.response import Response
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import AllowAny
from rest_framework import status
from rest_framework.pagination import PageNumberPagination

from .models import Board, TelemetryLog, RelayCommand
from .serializers import (
    BoardSerializer,
    TelemetryLogSerializer,
    TelemetryHistorySerializer,
    RelayControlPayloadSerializer,
)
from .mqtt import publish_control_command

logger = logging.getLogger(__name__)


def landing_page(request):
    """หน้าแรก - แสดง HTML landing page"""
    return JsonResponse({'message': 'SmartFarm Dashboard API - Welcome!'})


@api_view(['GET'])
@permission_classes([AllowAny])
def boards_api(request):
    """
    GET  /api/boards/
    แสดงรายการ board ทั้งหมด พร้อมค่า sensor ล่าสุด
    """
    # Prefetch เพื่อประสิทธิภาพ
    boards = Board.objects.prefetch_related(
        'telemetry_logs'
    ).order_by('-is_online', 'board_id')

    serializer = BoardSerializer(boards, many=True)
    return Response({
        'count': boards.count(),
        'results': serializer.data,
    })


@api_view(['GET'])
@permission_classes([AllowAny])
def board_detail_api(request, board_id):
    """
    GET  /api/boards/{board_id}/
    แสดงข้อมูล board + telemetry ล่าสุด
    """
    board = get_object_or_404(Board, board_id=board_id)
    serializer = BoardSerializer(board)
    return Response(serializer.data)


@api_view(['GET'])
@permission_classes([AllowAny])
def latest_telemetry_api(request, board_id):
    """
    GET  /api/boards/{board_id}/telemetry/latest/
    แสดงค่า sensor และ relay state ล่าสุด
    """
    board = get_object_or_404(Board, board_id=board_id)
    latest = board.latest_log

    if not latest:
        return Response(
            {'detail': 'No telemetry data available for this board'},
            status=status.HTTP_404_NOT_FOUND,
        )

    serializer = TelemetryLogSerializer(latest)
    return Response(serializer.data)


@api_view(['GET'])
@permission_classes([AllowAny])
def board_telemetry_history(request, board_id):
    """
    GET  /api/boards/{board_id}/telemetry/?limit=100&offset=0&from=2024-01-01T00:00:00Z
    แสดงประวัติ sensor data พร้อม pagination
    """
    board = get_object_or_404(Board, board_id=board_id)

    # Filter by timestamp ถ้าขอ
    queryset = board.telemetry_logs.all()

    from_param = request.query_params.get('from')
    if from_param:
        try:
            from_dt = timezone.datetime.fromisoformat(from_param)
            queryset = queryset.filter(received_at__gte=from_dt)
        except (ValueError, TypeError):
            pass

    # Pagination
    paginator = PageNumberPagination()
    paginator.page_size = int(request.query_params.get('limit', 100))
    page = paginator.paginate_queryset(queryset.order_by('-received_at'), request)

    if page is not None:
        serializer = TelemetryHistorySerializer(page, many=True)
        return paginator.get_paginated_response(serializer.data)

    serializer = TelemetryHistorySerializer(queryset, many=True)
    return Response({
        'count': queryset.count(),
        'results': serializer.data,
    })


@api_view(['POST'])
@permission_classes([AllowAny])
def relay_control(request, board_id):
    """
    POST /api/boards/{board_id}/control/relay/
    Body: {"relay1_pump": true, "relay2_fan": false, "relay3_heater": false}

    ส่งคำสั่งควบคุม relay ไปยัง ESP32 ผ่าน MQTT
    """
    board = get_object_or_404(Board, board_id=board_id)

    # Validate payload
    payload_serializer = RelayControlPayloadSerializer(data=request.data)
    if not payload_serializer.is_valid():
        return Response(
            payload_serializer.errors,
            status=status.HTTP_400_BAD_REQUEST,
        )

    # สร้าง MQTT control payload
    relays = {
        'relay1_pump': payload_serializer.validated_data.get('relay1_pump', False),
        'relay2_fan': payload_serializer.validated_data.get('relay2_fan', False),
        'relay3_heater': payload_serializer.validated_data.get('relay3_heater', False),
    }

    mqtt_payload = {
        'command': 'relay_control',
        'relays': relays,
    }

    try:
        # ส่งคำสั่งไปยัง ESP32
        publish_control_command(board_id, mqtt_payload)

        # บันทึกใน database
        RelayCommand.objects.create(
            board=board,
            command='relay_control',
            payload=mqtt_payload,
            sent_by=request.user.username if request.user.is_authenticated else 'anonymous',
        )

        return Response({
            'status': 'sent',
            'board_id': board_id,
            'command': 'relay_control',
            'relays': relays,
        })

    except Exception as e:
        logger.exception(f"Failed to send relay control command for {board_id}")
        return Response(
            {'error': 'Failed to send command to board'},
            status=status.HTTP_500_INTERNAL_SERVER_ERROR,
        )


@api_view(['POST'])
@permission_classes([AllowAny])
def reboot_board(request, board_id):
    """
    POST /api/boards/{board_id}/control/reboot/
    ส่งคำสั่ง reboot ไปยัง ESP32
    """
    board = get_object_or_404(Board, board_id=board_id)

    mqtt_payload = {'command': 'reboot'}

    try:
        publish_control_command(board_id, mqtt_payload)

        RelayCommand.objects.create(
            board=board,
            command='reboot',
            payload=mqtt_payload,
            sent_by=request.user.username if request.user.is_authenticated else 'anonymous',
        )

        return Response({
            'status': 'sent',
            'board_id': board_id,
            'command': 'reboot',
        })

    except Exception as e:
        logger.exception(f"Failed to send reboot command for {board_id}")
        return Response(
            {'error': 'Failed to send command to board'},
            status=status.HTTP_500_INTERNAL_SERVER_ERROR,
        )


@api_view(['POST'])
@permission_classes([AllowAny])
def ping_board(request, board_id):
    """
    POST /api/boards/{board_id}/control/ping/
    Ping board เพื่อตรวจสอบว่าออนไลน์
    """
    board = get_object_or_404(Board, board_id=board_id)

    mqtt_payload = {'command': 'ping'}

    try:
        publish_control_command(board_id, mqtt_payload)

        RelayCommand.objects.create(
            board=board,
            command='ping',
            payload=mqtt_payload,
            sent_by=request.user.username if request.user.is_authenticated else 'anonymous',
        )

        return Response({
            'status': 'sent',
            'board_id': board_id,
            'command': 'ping',
        })

    except Exception as e:
        logger.exception(f"Failed to send ping command for {board_id}")
        return Response(
            {'error': 'Failed to send command to board'},
            status=status.HTTP_500_INTERNAL_SERVER_ERROR,
        )
import logging

from django.contrib import messages
from django.db.models import Prefetch
from django.http import HttpResponseBadRequest, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_GET, require_POST

from .models import Board, RelayCommand, TelemetryLog
from .mqtt import publish_control_command

logger = logging.getLogger(__name__)


def _board_queryset():
	return Board.objects.prefetch_related(
		Prefetch(
			"telemetry_logs",
			queryset=TelemetryLog.objects.order_by("-received_at"),
			to_attr="prefetched_telemetry_logs",
		)
	)


def _parse_json_body(request):
	try:
		return json.loads(request.body.decode("utf-8") or "{}")
	except json.JSONDecodeError:
		return None


def _bool_from_request_value(value):
	if isinstance(value, bool):
		return value
	return str(value).strip().lower() in {"1", "true", "on", "yes"}


def _build_relay_payload(data):
	return {
		"command": RelayCommand.COMMAND_RELAY,
		"relays": {
			"relay1_pump": _bool_from_request_value(data.get("relay1_pump", False)),
			"relay2_fan": _bool_from_request_value(data.get("relay2_fan", False)),
			"relay3_heater": _bool_from_request_value(data.get("relay3_heater", False)),
		},
	}


def _create_command(board, command, payload, sent_by):
	RelayCommand.objects.create(
		board=board,
		command=command,
		payload=payload,
		sent_by=sent_by,
	)
	publish_control_command(board.board_id, payload)


def _create_optimistic_relay_snapshot(board, relays):
    """Create an immediate local relay-state snapshot to avoid waiting for telemetry interval."""
    latest = board.latest_log
    TelemetryLog.objects.create(
        board=board,
        received_at=timezone.now(),
        water_temp=latest.water_temp if latest else None,
        air_temp=latest.air_temp if latest else None,
        air_humidity=latest.air_humidity if latest else None,
        rssi=latest.rssi if latest else None,
        relay1_pump=bool(relays.get("relay1_pump", False)),
        relay2_fan=bool(relays.get("relay2_fan", False)),
        relay3_heater=bool(relays.get("relay3_heater", False)),
    )


def landing_page(request):
	boards = _board_queryset().order_by("board_id")
	selected_board_id = request.GET.get("board")
	selected_board = boards.filter(board_id=selected_board_id).first() if selected_board_id else boards.first()
	recent_logs = selected_board.prefetched_telemetry_logs[:10] if selected_board else []
	online_count = sum(1 for board in boards if board.is_online)

	context = {
		"boards": boards,
		"online_count": online_count,
		"selected_board": selected_board,
		"recent_logs": recent_logs,
	}
	return render(request, "myapp/landing.html", context)


@require_GET
def boards_api(request):
	boards = _board_queryset().order_by("board_id")
	payload = []
	for board in boards:
		latest = board.latest_log
		payload.append(
			{
				"board_id": board.board_id,
				"name": board.name,
				"firmware": board.firmware,
				"ip_address": board.ip_address,
				"is_online": board.is_online,
				"last_seen": board.last_seen.isoformat() if board.last_seen else None,
				"uptime": board.uptime,
				"latest": {
					"received_at": latest.received_at.isoformat() if latest else None,
					"water_temp": latest.water_temp if latest else None,
					"air_temp": latest.air_temp if latest else None,
					"air_humidity": latest.air_humidity if latest else None,
					"rssi": latest.rssi if latest else None,
					"relay1_pump": latest.relay1_pump if latest else None,
					"relay2_fan": latest.relay2_fan if latest else None,
					"relay3_heater": latest.relay3_heater if latest else None,
				},
			}
		)
	return JsonResponse({"results": payload})


@require_GET
def board_detail_api(request, board_id):
	board = get_object_or_404(_board_queryset(), board_id=board_id)
	latest = board.latest_log
	return JsonResponse(
		{
			"board_id": board.board_id,
			"name": board.name,
			"firmware": board.firmware,
			"ip_address": board.ip_address,
			"is_online": board.is_online,
			"last_seen": board.last_seen.isoformat() if board.last_seen else None,
			"uptime": board.uptime,
			"latest": {
				"received_at": latest.received_at.isoformat() if latest else None,
				"water_temp": latest.water_temp if latest else None,
				"air_temp": latest.air_temp if latest else None,
				"air_humidity": latest.air_humidity if latest else None,
				"rssi": latest.rssi if latest else None,
				"relay1_pump": latest.relay1_pump if latest else None,
				"relay2_fan": latest.relay2_fan if latest else None,
				"relay3_heater": latest.relay3_heater if latest else None,
			},
		}
	)


@require_GET
def latest_telemetry_api(request, board_id):
	board = get_object_or_404(Board, board_id=board_id)
	latest = board.telemetry_logs.order_by("-received_at").first()
	if latest is None:
		return JsonResponse({"board_id": board.board_id, "latest": None})
	return JsonResponse(
		{
			"board_id": board.board_id,
			"latest": {
				"received_at": latest.received_at.isoformat(),
				"water_temp": latest.water_temp,
				"air_temp": latest.air_temp,
				"air_humidity": latest.air_humidity,
				"rssi": latest.rssi,
				"relay1_pump": latest.relay1_pump,
				"relay2_fan": latest.relay2_fan,
				"relay3_heater": latest.relay3_heater,
			},
		}
	)


@require_POST
def relay_control(request, board_id):
    board = get_object_or_404(Board, board_id=board_id)
    data = _parse_json_body(request) if request.content_type == "application/json" else request.POST
    if data is None:
        return HttpResponseBadRequest("Invalid JSON payload")

    payload = _build_relay_payload(data)
    sent_by = request.user.get_username() if request.user.is_authenticated else "dashboard"

    try:
        _create_command(board, RelayCommand.COMMAND_RELAY, payload, sent_by)
        _create_optimistic_relay_snapshot(board, payload.get("relays", {}))
    except Exception as exc:
        logger.exception("Failed to publish relay command for %s", board.board_id)
        if request.content_type == "application/json":
            return JsonResponse({"error": str(exc)}, status=503)
        messages.error(request, f"MQTT publish failed: {exc}")
        return redirect(f"/?board={board.board_id}")

    if request.content_type == "application/json":
        return JsonResponse(
            {
                "status": "ok",
                "mode": "optimistic",
                "note": "Relay state updated immediately; device telemetry will confirm on next cycle.",
                "payload": payload,
            }
        )

    messages.success(
        request,
        f"Sent relay command to {board.board_id}. UI updated immediately and will be confirmed by telemetry.",
    )
    return redirect(f"/?board={board.board_id}")


@require_POST
def reboot_board(request, board_id):
	board = get_object_or_404(Board, board_id=board_id)
	payload = {"command": RelayCommand.COMMAND_REBOOT}
	sent_by = request.user.get_username() if request.user.is_authenticated else "dashboard"

	try:
		_create_command(board, RelayCommand.COMMAND_REBOOT, payload, sent_by)
	except Exception as exc:
		logger.exception("Failed to publish reboot command for %s", board.board_id)
		if request.content_type == "application/json":
			return JsonResponse({"error": str(exc)}, status=503)
		messages.error(request, f"MQTT publish failed: {exc}")
		return redirect(f"/?board={board.board_id}")

	if request.content_type != "application/json":
		messages.success(request, f"Sent reboot command to {board.board_id}")
		return redirect(f"/?board={board.board_id}")
	return JsonResponse({"status": "ok", "payload": payload})


@require_POST
def ping_board(request, board_id):
	board = get_object_or_404(Board, board_id=board_id)
	payload = {"command": RelayCommand.COMMAND_PING}
	sent_by = request.user.get_username() if request.user.is_authenticated else "dashboard"

	try:
		_create_command(board, RelayCommand.COMMAND_PING, payload, sent_by)
	except Exception as exc:
		logger.exception("Failed to publish ping command for %s", board.board_id)
		if request.content_type == "application/json":
			return JsonResponse({"error": str(exc)}, status=503)
		messages.error(request, f"MQTT publish failed: {exc}")
		return redirect(f"/?board={board.board_id}")

	if request.content_type != "application/json":
		messages.success(request, f"Sent ping command to {board.board_id}")
		return redirect(f"/?board={board.board_id}")
	return JsonResponse({"status": "ok", "payload": payload})
