import asyncio
import json
import logging
from typing import Any, Dict

import websockets

logger = logging.getLogger(__name__)

class LspClient:
    """
    An asynchronous client for communicating with an LSP server over WebSockets.
    """
    def __init__(self, language_id: str, host: str = "127.0.0.1", port: int = 8000):
        self.uri = f"ws://{host}:{port}/ws/{language_id}"
        self._websocket = None
        self._message_id = 1
        self._responses: Dict[int, asyncio.Future] = {}

    async def connect(self):
        """
        Connects to the WebSocket server.
        """
        logger.info(f"Connecting to {self.uri}...")
        self._websocket = await websockets.connect(self.uri)
        # Start a background task to listen for incoming messages
        self._listener_task = asyncio.create_task(self._listen())
        logger.info("Connection established.")

    async def _listen(self):
        """
        Listens for incoming messages and routes them.
        """
        try:
            async for message in self._websocket:
                data = json.loads(message)
                if 'id' in data and data['id'] in self._responses:
                    # This is a response to a request we sent
                    future = self._responses.pop(data['id'])
                    future.set_result(data)
                else:
                    # This is a notification from the server
                    logger.info(f"Received notification: {data}")
        except websockets.exceptions.ConnectionClosed:
            logger.info("Connection was closed.")
        except Exception as e:
            logger.error(f"Listener error: {e}")

    async def _send_request(self, method: str, params: Dict[str, Any]) -> Dict[str, Any]:
        """
        Sends a JSON-RPC request and waits for the response.
        """
        if not self._websocket:
            raise ConnectionError("Client is not connected.")

        request_id = self._message_id
        self._message_id += 1

        request = {
            "jsonrpc": "2.0",
            "id": request_id,
            "method": method,
            "params": params,
        }

        future = asyncio.get_event_loop().create_future()
        self._responses[request_id] = future

        logger.info(f"Sending request {request_id} ({method}): {request}")
        await self._websocket.send(json.dumps(request))

        # Wait for the response
        return await asyncio.wait_for(future, timeout=10.0)

    async def initialize(self, root_uri: str) -> Dict[str, Any]:
        """
        Sends the 'initialize' request to the LSP server.
        """
        params = {
            "processId": None,
            "rootUri": root_uri,
            "capabilities": {},
            "trace": "off",
        }
        return await self._send_request("initialize", params)

    async def _send_notification(self, method: str, params: Dict[str, Any]):
        """
        Sends a JSON-RPC notification.
        """
        if not self._websocket:
            raise ConnectionError("Client is not connected.")

        notification = {
            "jsonrpc": "2.0",
            "method": method,
            "params": params,
        }
        logger.info(f"Sending notification ({method}): {notification}")
        await self._websocket.send(json.dumps(notification))

    async def get_definition(self, file_uri: str, line: int, character: int) -> Dict[str, Any]:
        """
        Sends a 'textDocument/definition' request.
        """
        params = {
            "textDocument": {"uri": file_uri},
            "position": {"line": line, "character": character},
        }
        return await self._send_request("textDocument/definition", params)

    async def did_open(self, file_uri: str, language_id: str, text: str):
        """
        Sends a 'textDocument/didOpen' notification.
        """
        params = {
            "textDocument": {
                "uri": file_uri,
                "languageId": language_id,
                "version": 1,
                "text": text,
            }
        }
        await self._send_notification("textDocument/didOpen", params)

    async def shutdown(self) -> Dict[str, Any]:
        """
        Sends the 'shutdown' request.
        """
        return await self._send_request("shutdown", {})

    async def exit(self):
        """
        Sends the 'exit' notification.
        """
        await self._send_notification("exit", {})

    async def close(self):
        """
        Closes the WebSocket connection.
        """
        if self._listener_task:
            self._listener_task.cancel()
        if self._websocket:
            await self._websocket.close()
            logger.info("Connection closed.")
