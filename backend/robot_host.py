"""FastAPI entry point for the LAN robot audio transport."""

import asyncio
from collections.abc import Callable

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from pipecat.pipeline.worker import PipelineWorker
from pipecat.workers.runner import WorkerRunner

from backend.modules.voice_agent.application.turns import TurnCoordinator
from backend.modules.voice_agent.infrastructure.robot_transport import RobotSerializer, RobotTransport, parse_envelope


def create_robot_app(build_worker: Callable[[RobotTransport, TurnCoordinator], PipelineWorker]) -> FastAPI:
    app = FastAPI()
    occupied = False

    @app.websocket("/ws/robot")
    async def robot(socket: WebSocket) -> None:
        nonlocal occupied
        await socket.accept()
        if occupied:
            await socket.close(code=1013, reason="Robot host is busy")
            return
        occupied = True
        try:
            message = await asyncio.wait_for(socket.receive(), timeout=10)
            if message["type"] == "websocket.disconnect":
                return
            hello = parse_envelope(message.get("text") or "")
            if (hello.get("topic") != "system.hello" or not isinstance(hello["data"].get("device_id"), str)
                    or not hello["data"]["device_id"].strip()):
                raise ValueError("Expected system.hello")
        except (ValueError, RecursionError, TimeoutError):
            await socket.close(code=1002, reason="Expected RDP system.hello")
            return
        except WebSocketDisconnect:
            return
        except Exception:
            occupied = False
            raise

        try:
            coordinator = TurnCoordinator(robot=True)
            serializer = RobotSerializer(socket)
            transport = RobotTransport(socket, serializer, coordinator)
            worker = build_worker(transport, coordinator)
            runner = WorkerRunner(handle_sigint=False)

            @worker.event_handler("on_pipeline_started")
            async def begin_capture(_worker, _frame):
                await socket.send_text(serializer.request("audio.set_mic_capture", stream=True))

            @transport.event_handler("on_client_disconnected")
            async def disconnect(_transport, _socket):
                await runner.cancel()

            await runner.add_workers(worker)
            await runner.run()
        except WebSocketDisconnect:
            pass
        except Exception:
            from starlette.websockets import WebSocketState

            if socket.application_state == WebSocketState.CONNECTED:
                await socket.close(code=1011, reason="Robot voice worker failed")
            raise
        finally:
            occupied = False

    return app
