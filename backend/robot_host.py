"""FastAPI entry point for the LAN robot audio transport."""

import asyncio
from collections.abc import Callable

from fastapi import FastAPI, HTTPException, Request, WebSocket, WebSocketDisconnect
from pipecat.pipeline.worker import PipelineWorker
from pipecat.workers.runner import WorkerRunner

from backend.modules.voice_agent.application.turns import TurnCoordinator
from backend.modules.voice_agent.infrastructure.host_output_volume import HostOutputVolume
from backend.modules.voice_agent.infrastructure.robot_transport import RobotSerializer, RobotTransport, parse_envelope


def create_robot_app(
    build_worker: Callable[[RobotTransport, TurnCoordinator], PipelineWorker],
    *, output_device_index: int | None = None, realtime: bool = False,
) -> FastAPI:
    app = FastAPI()
    occupied = False
    active: dict = {}

    def controller(request: Request):
        if request.client is None or request.client.host not in ("127.0.0.1", "::1"):
            raise HTTPException(403, "Controls are available only from the host computer.")
        if not active:
            raise HTTPException(409, "No robot is connected.")
        return active["serializer"]

    @app.get("/robot/status")
    async def robot_status(request: Request):
        serializer = controller(request)
        capabilities = await serializer.call("system.get_capabilities")
        try:
            telemetry = await asyncio.wait_for(active["telemetry"].get(), timeout=5)
        except TimeoutError as error:
            raise HTTPException(504, "The robot did not send telemetry.") from error
        return {"hello": active["hello"], "capabilities": capabilities, "telemetry": telemetry}

    @app.put("/robot/volume")
    async def robot_volume(request: Request, level: float):
        if not 0 <= level <= 1:
            raise HTTPException(422, "Volume must be between 0 and 1.")
        controller(request)
        active["volume"].set_level(level)
        return {"level": level, "output": "laptop"}

    @app.post("/robot/restart")
    async def robot_restart(request: Request):
        return await controller(request).call("system.reboot", delay_ms=500)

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
                occupied = False
                return
            hello = parse_envelope(message.get("text") or "")
            if (hello.get("topic") != "system.hello" or not isinstance(hello["data"].get("device_id"), str)
                    or not hello["data"]["device_id"].strip()):
                raise ValueError("Expected system.hello")
        except (ValueError, RecursionError, TimeoutError):
            occupied = False
            await socket.close(code=1002, reason="Expected RDP system.hello")
            return
        except WebSocketDisconnect:
            occupied = False
            return
        except Exception:
            occupied = False
            raise

        try:
            coordinator = TurnCoordinator(robot=True)
            serializer = RobotSerializer(socket)
            volume = HostOutputVolume()
            active.update(serializer=serializer, hello=hello["data"], telemetry=asyncio.Queue(maxsize=1), volume=volume)
            original_deserialize = serializer.deserialize

            async def receive_with_telemetry(data):
                frame = await original_deserialize(data)
                if frame is not None and isinstance(data, str):
                    envelope = parse_envelope(data)
                    if envelope.get("topic") == "sensor.telemetry":
                        queue = active.get("telemetry")
                        if queue is not None:
                            if queue.full():
                                queue.get_nowait()
                            queue.put_nowait(envelope["data"])
                return frame

            serializer.deserialize = receive_with_telemetry
            transport = RobotTransport(
                socket,
                serializer,
                coordinator,
                output_device_index=output_device_index,
                volume=volume,
                realtime=realtime,
            )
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
            active.clear()
            occupied = False

    return app
