import subprocess
import logging
import asyncio
from typing import Dict

logger = logging.getLogger(__name__)

class LanguageServerManager:
    """
    Manages the lifecycle of Language Server Protocol (LSP) subprocesses.
    """
    def __init__(self):
        self._servers: Dict[str, asyncio.subprocess.Process] = {}
        # A mapping from languageId to the command to start the server
        self.lsp_commands = {
            "python": ["pylsp"]
            # Add other languages here, e.g., "typescript": ["typescript-language-server", "--stdio"]
        }

    async def start(self, language_id: str) -> asyncio.subprocess.Process:
        """
        Starts the LSP server for a given language if not already running.
        """
        if language_id in self._servers and self._servers[language_id].returncode is None:
            logger.info(f"LSP server for {language_id} is already running.")
            return self._servers[language_id]

        command = self.lsp_commands.get(language_id)
        if not command:
            raise ValueError(f"LSP server command not found for language: {language_id}")

        logger.info(f"Starting LSP server for {language_id} with command: {' '.join(command)}")
        try:
            process = await asyncio.create_subprocess_exec(
                *command,
                stdin=asyncio.subprocess.PIPE,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )
            self._servers[language_id] = process
            logger.info(f"LSP server for {language_id} started with PID {process.pid}.")
            return process
        except FileNotFoundError:
            logger.error(f"Command not found: {command[0]}. Is it installed and in your PATH?")
            raise
        except Exception as e:
            logger.error(f"Failed to start LSP server for {language_id}: {e}")
            raise

    def get_server(self, language_id: str) -> asyncio.subprocess.Process:
        """
        Retrieves a running LSP server instance.
        """
        return self._servers.get(language_id)

    def stop_all(self):
        """
        Stops all running LSP servers.
        """
        logger.info("Stopping all LSP servers...")
        for language_id, process in self._servers.items():
            if process.returncode is None:
                try:
                    process.terminate()
                    logger.info(f"Terminated LSP server for {language_id} (PID: {process.pid}).")
                except Exception as e:
                    logger.error(f"Error terminating LSP server for {language_id}: {e}")
        self._servers.clear()
