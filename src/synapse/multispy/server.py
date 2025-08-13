from fastapi import FastAPI, WebSocket, WebSocketDisconnect
import logging
import asyncio
import json
from typing import Dict

from .manager import LanguageServerManager

# Configure logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

app = FastAPI()
lsp_manager = LanguageServerManager()


async def read_lsp_message(stream: asyncio.StreamReader) -> Dict:
    """Reads a single JSON-RPC message from the LSP server."""
    header_lines = []
    content_length = -1

    while True:
        line = await stream.readline()
        if not line:
            raise asyncio.IncompleteReadError("Connection closed while reading headers.", None)
        line = line.decode('utf-8').strip()
        if not line:
            break # End of headers
        header_lines.append(line)
        if line.lower().startswith('content-length'):
            content_length = int(line.split(':')[1].strip())

    if content_length == -1:
        raise ValueError(f"Missing Content-Length header. Headers received: {header_lines}")

    body = await stream.readexactly(content_length)
    return json.loads(body.decode('utf-8'))

async def write_lsp_message(stream: asyncio.StreamWriter, data: Dict):
    """Writes a single JSON-RPC message to the LSP server."""
    body = json.dumps(data).encode('utf-8')
    header = f"Content-Length: {len(body)}\r\n\r\n".encode('utf-8')

    stream.write(header + body)
    await stream.drain()


@app.on_event("shutdown")
def shutdown_event():
    lsp_manager.stop_all()

async def _forward_from_client(websocket: WebSocket, writer: asyncio.StreamWriter):
    """Task to forward messages from the client to the LSP server."""
    try:
        while True:
            data = await websocket.receive_text()
            logger.info(f"Client -> LSP: {data}")
            await write_lsp_message(writer, json.loads(data))
    except WebSocketDisconnect:
        logger.info("Client disconnected.")

async def _forward_to_client(websocket: WebSocket, reader: asyncio.StreamReader):
    """Task to forward messages from the LSP server to the client."""
    try:
        while True:
            response = await read_lsp_message(reader)
            logger.info(f"LSP -> Client: {json.dumps(response)}")
            await websocket.send_text(json.dumps(response))
    except (WebSocketDisconnect, asyncio.IncompleteReadError):
        logger.info("Connection closed (client disconnected or LSP stream ended).")
    except Exception as e:
        logger.error(f"Error in LSP->Client forwarder: {e}", exc_info=True)

@app.websocket("/ws/{language_id}")
async def lsp_websocket(websocket: WebSocket, language_id: str):
    await websocket.accept()
    lsp_process = None
    try:
        lsp_process = await lsp_manager.start(language_id)
        if not lsp_process or lsp_process.returncode is not None:
            await websocket.close(code=1011, reason=f"Could not start or connect to LSP server for {language_id}")
            return

        client_task = asyncio.create_task(_forward_from_client(websocket, lsp_process.stdin))
        lsp_task = asyncio.create_task(_forward_to_client(websocket, lsp_process.stdout))

        done, pending = await asyncio.wait(
            [client_task, lsp_task], return_when=asyncio.FIRST_COMPLETED
        )

        for task in pending:
            task.cancel()

    except ValueError as e:
        logger.error(f"ValueError: {e}")
        await websocket.close(code=1011, reason=str(e))
    except Exception as e:
        logger.error(f"An unexpected error occurred: {e}", exc_info=True)
        await websocket.close(code=1011, reason="Internal server error")
    finally:
        logger.info(f"Connection for {language_id} closed.")
