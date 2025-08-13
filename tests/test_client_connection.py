import asyncio
import subprocess
import time
import pytest
from synapse.client.client import LspClient

@pytest.fixture(scope="module")
def server():
    """Fixture to start and stop the multispy server."""
    process = subprocess.Popen(["poetry", "run", "python", "main.py"])
    time.sleep(3) # Give the server some time to start
    yield
    process.terminate()
    process.wait()

@pytest.mark.asyncio
async def test_client_connection(server):
    """
    Tests that the LspClient can connect to the server, initialize, and disconnect.
    """
    client = LspClient(language_id="python")
    try:
        await client.connect()

        # The rootUri should be a path to a real directory.
        # For this test, we can use the current working directory.
        # In a real scenario, this would be the root of the project being analyzed.
        import os
        root_uri = f"file://{os.getcwd()}"

        response = await client.initialize(root_uri=root_uri)

        assert "capabilities" in response["result"]
        print("Initialize response received:", response)

    finally:
        await client.close()
