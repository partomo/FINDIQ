"""Check recovery after a Realtime connection closes."""

import unittest
from unittest.mock import AsyncMock, patch

from backend.main import RealtimeConnectionLost, is_realtime_connection_loss, run_voice_with_reconnect


class RealtimeConnectionTests(unittest.IsolatedAsyncioTestCase):
    def test_detects_closed_connection_without_retrying_unrelated_errors(self):
        self.assertTrue(is_realtime_connection_loss(
            "Error sending client event: sent 1011 (internal error) keepalive ping timeout; no close frame received"
        ))
        self.assertFalse(is_realtime_connection_loss("Invalid audio format"))

    async def test_recreates_session_after_connection_loss(self):
        with (
            patch("backend.main.run_voice", new_callable=AsyncMock) as run,
            patch("backend.main.asyncio.sleep", new_callable=AsyncMock) as sleep,
        ):
            run.side_effect = [RealtimeConnectionLost(), None]
            await run_voice_with_reconnect(None)
            self.assertEqual(run.await_count, 2)
            sleep.assert_awaited_once_with(2)

    async def test_stops_after_repeated_connection_losses(self):
        with (
            patch("backend.main.run_voice", new_callable=AsyncMock) as run,
            patch("backend.main.asyncio.sleep", new_callable=AsyncMock) as sleep,
        ):
            run.side_effect = RealtimeConnectionLost()
            with self.assertRaisesRegex(RuntimeError, "three reconnect attempts"):
                await run_voice_with_reconnect(None)
            self.assertEqual(run.await_count, 4)
            self.assertEqual(sleep.await_count, 3)
