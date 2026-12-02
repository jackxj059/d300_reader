"""Continuously read D300 Modbus fields and forward them to Core."""

import os
import threading
from datetime import datetime
from pathlib import Path

import requests
from core_sdk import BaseFeatureWorker

from .utils.rs485_reader.rs485_reader import Modbus


FIELDS = [
    {"address": 10258, "name": "R.S相電壓"},
    {"address": 10260, "name": "S.T相電壓"},
    {"address": 10262, "name": "R.T相電壓"},
    {"address": 10339, "name": "電源頻率"},
    {"address": 10341, "name": "電池電壓"},
    {"address": 10385, "name": "啟動壓降"},
    {"address": 10376, "name": "發電機轉速"},
    {"address": 10361, "name": "油壓"},
    {"address": 10362, "name": "冷卻液溫度"},
    {"address": 10622, "name": "發電機運轉時間"},
    {"address": 10626, "name": "預計維護天數"},
    {"address": 10270, "name": "R相電流"},
    {"address": 10272, "name": "S相電流"},
    {"address": 10274, "name": "T相電流"},
    {"address": 10605, "name": "目前狀態"},
    {"address": 10363, "name": "油量"},
    {
        "address": 10536,
        "read_address": 10510,
        "name": "alarm list (Fail To Start)",
    },
    {"address": 11555, "count": 14, "name": "function flag"},
]

INVALID_REGISTER_VALUE = 0x7FFF


def _float_setting(name, default):
    return float(os.environ.get(name, default))


def _int_setting(name, default):
    return int(os.environ.get(name, default))


def _decode_bits(registers):
    return [
        bit
        for register in registers
        for bit in ((register >> index) & 1 for index in range(16))
    ]


def _decode_field(field, registers):
    if registers is None:
        return None
    if field["address"] == 10536:
        if registers[0] == INVALID_REGISTER_VALUE:
            return None
        return 98 if registers[0] & (1 << 2) else 0
    if field["address"] == 11555:
        return _decode_bits(registers)[46]
    return registers[0] if len(registers) == 1 else registers


class D300ReaderWorker(BaseFeatureWorker):
    name = "d300_reader"

    def __init__(self):
        super().__init__()
        self.thread = None
        self.server_url = os.environ.get(
            "D300_SERVER_URL", "http://127.0.0.1:8000"
        ).rstrip("/")
        self.host = os.environ.get("D300_TCP_IP", "192.168.0.62")
        self.port = _int_setting("D300_TCP_PORT", 502)
        self.device_id = os.environ.get("D300_DEVICE_ID", "305")
        self.modbus_retry = _int_setting("D300_MODBUS_RETRY", 1)
        self.modbus_timeout = _float_setting("D300_MODBUS_TIMEOUT", 1)
        self.request_delay = _float_setting("D300_REQUEST_DELAY", 2)
        self.error_backoff = _float_setting("D300_ERROR_BACKOFF", 120)
        self.request_timeout = _float_setting("D300_REQUEST_TIMEOUT", 10)
        self.scada_guard_after = _float_setting("D300_SCADA_GUARD_AFTER", 2)
        self.heartbeat_path = Path(
            os.environ.get("D300_SCADA_HEARTBEAT_PATH", "/tmp/d300_scada_heartbeat")
        )

    def start(self):
        self.thread = threading.Thread(
            target=self._run,
            name="d300-modbus-reader",
            daemon=True,
        )
        self.thread.start()

    def _run(self):
        field_index = 0
        pending_fields = {}
        last_heartbeat = None

        while not self.should_stop():
            scada_busy, heartbeat = self._scada_activity_since(last_heartbeat)
            if scada_busy:
                self._log("SCADA activity detected; flushing pending fields")
                last_heartbeat = heartbeat
                self._flush(pending_fields)
                if self.stop_event.wait(self.scada_guard_after):
                    break
                continue

            definition = FIELDS[field_index]
            field, heartbeat, interrupted = self._read_field(
                definition, last_heartbeat
            )
            if interrupted:
                last_heartbeat = heartbeat
                self._flush(pending_fields)
                if self.stop_event.wait(self.scada_guard_after):
                    break
                continue

            address = definition["address"]
            field_index = (field_index + 1) % len(FIELDS)
            if field is None:
                pending_fields.pop(address, None)
                self._log(
                    f"read failed; pausing Modbus polling for "
                    f"{self.error_backoff:g}s"
                )
                if self.stop_event.wait(self.error_backoff):
                    break
                continue

            pending_fields[address] = field
            if field_index == 0:
                self._flush(pending_fields)
            if self.stop_event.wait(self.request_delay):
                break

    def _read_field(self, field, last_heartbeat):
        modbus = Modbus(
            f"{self.host}:{self.port}",
            timeout=self.modbus_timeout,
            rs485Type="tcp",
            auto_connect=False,
        )
        modbus.retry = self.modbus_retry
        try:
            scada_busy, heartbeat = self._scada_activity_since(last_heartbeat)
            if scada_busy:
                self._log("read deferred before Modbus connect due to SCADA activity")
                return None, heartbeat, True
            if not modbus.connect():
                self._log(f"connection failed for address {field['address']}")
                return None, heartbeat, False

            read_address = field.get("read_address", field["address"])
            registers = modbus.getData(read_address, count=field.get("count", 1))
            value = _decode_field(field, registers)
            if value is None:
                self._log(f"read skipped address={read_address} raw={registers!r}")
                return None, heartbeat, False

            self._log(
                f"read address={read_address} name={field['name']!r} "
                f"raw={registers!r} value={value!r}"
            )
            return {"address": field["address"], "value": value}, heartbeat, False
        finally:
            modbus.disconnect()

    def _flush(self, pending_fields):
        fields = list(pending_fields.values())
        pending_fields.clear()
        if not fields:
            return

        payload = {
            "controller": [
                {
                    "rs485_data": {
                        "connection_type": "tcp",
                        "tcp_port": str(self.port),
                        "host": self.host,
                        "fields": fields,
                    },
                    "name": "generator",
                }
            ]
        }
        url = f"{self.server_url}/api/app_iot_module/device_data/{self.device_id}/"
        try:
            response = requests.put(url, json=payload, timeout=self.request_timeout)
            response.raise_for_status()
            self._log(f"PUT status={response.status_code} fields={fields!r}")
        except requests.RequestException as error:
            self._log(f"PUT failed: {error}; fields discarded")

    def _scada_activity_since(self, last_heartbeat):
        try:
            heartbeat = self.heartbeat_path.stat().st_mtime
        except OSError:
            return False, last_heartbeat
        return heartbeat != last_heartbeat, heartbeat

    def _log(self, message):
        timestamp = datetime.now().astimezone().isoformat(timespec="milliseconds")
        print(f"[d300_reader] {timestamp} {message}", flush=True)

    def stop(self):
        if self.thread is not None:
            self.thread.join(timeout=10)
