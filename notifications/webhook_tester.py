import asyncio
import websockets
import json


async def test_websocket():
    uri = "ws://127.0.0.1:8000/ws/notifications/2/?token=eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJpZCI6MiwiZXhwIjo5NjY3OTk5MTgxLCJwaG9uZV9udW1iZXIiOiIrOTIzMDk4Njg1MDIyIn0.4HyqjlegdT_gzB_iLQz8_SPywdo4S_xpCK4ah7N8jbM"

    try:
        async with websockets.connect(uri) as websocket:
            print("Connected to WebSocket")

            # Send a message to request notifications
            await websocket.send(json.dumps({"action": "get_unread_notifications"}))

            # Wait for response
            response = await websocket.recv()
            print(f"Received: {response}")

            # Keep connection open for a while
            await asyncio.sleep(10)
    except Exception as e:
        print(f"Error: {e}")


asyncio.run(test_websocket())
