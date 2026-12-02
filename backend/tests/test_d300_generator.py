from unittest import TestCase
from unittest.mock import patch

from ..workers.d300_generator import D300ReaderWorker, FIELDS, _decode_field


class D300GeneratorTests(TestCase):
    def test_alarm_decoder_rejects_d300_invalid_value(self):
        alarm_field = next(field for field in FIELDS if field["address"] == 10536)

        self.assertIsNone(_decode_field(alarm_field, [0x7FFF]))
        self.assertEqual(_decode_field(alarm_field, [0b100]), 98)
        self.assertEqual(_decode_field(alarm_field, [0]), 0)

    def test_failed_read_pauses_before_next_field(self):
        worker = D300ReaderWorker()

        with patch.object(
            worker,
            "_read_field",
            return_value=(None, None, False),
        ), patch.object(worker.stop_event, "wait", return_value=True) as wait:
            worker._run()

        wait.assert_called_once_with(worker.error_backoff)
