import asyncio
import os
import logging
from synapse.client.client import LspClient

# Configure logging to see the output from the client
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')

async def main():
    """
    An example script to demonstrate the use of the LspClient.
    """
    # --- 1. Setup Project and File Paths ---
    # The root of the project we want to analyze
    project_root = os.path.abspath("example_project")
    project_root_uri = f"file://{project_root}"

    # The specific file we want to look at
    file_path = os.path.join(project_root, "greetings.py")
    file_uri = f"file://{file_path}"

    # --- 2. Instantiate and Connect the Client ---
    # We specify "python" as we're connecting to the python LSP server
    client = LspClient(language_id="python")

    try:
        await client.connect()

        # --- 3. Initialize the LSP Server ---
        # This tells the server about our project root and its capabilities.
        print("--- Initializing LSP server...")
        init_response = await client.initialize(root_uri=project_root_uri)
        print("Initialize Response:", init_response)

        # --- 4. Open the Document ---
        # We need to tell the server that we have the file "open".
        # We also send the content of the file.
        print("\n--- Sending textDocument/didOpen notification...")
        with open(file_path, "r") as f:
            file_content = f.read()
        await client.did_open(file_uri, "python", file_content)
        print("didOpen notification sent.")

        # --- 5. Ask for a Definition ---
        # We want to find the definition of `hello_world` which is called
        # on line 8, character 15 of greetings.py.
        print("\n--- Requesting definition for 'hello_world'...")
        definition_response = await client.get_definition(file_uri, line=7, character=15) # 0-indexed
        print("Definition Response:", definition_response)

        if definition_response and definition_response.get("result"):
            def_location = definition_response["result"]
            print(f"\n✅ Found definition at: {def_location['uri']}:{def_location['range']['start']['line']+1}")
        else:
            print("\n❌ Could not find definition.")

    except Exception as e:
        logging.error(f"An error occurred: {e}", exc_info=True)

    finally:
        # --- 6. Shutdown the Connection ---
        print("\n--- Shutting down server connection...")
        shutdown_response = await client.shutdown()
        print("Shutdown Response:", shutdown_response)

        await client.exit()
        print("Exit notification sent.")

        await client.close()
        print("Client connection closed.")


if __name__ == "__main__":
    # Ensure the multispy server is running before executing this script:
    # `poetry run python main.py`
    asyncio.run(main())
