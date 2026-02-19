import cv2
import asyncio
import json
import base64
import websockets

async def send_frames(websocket, path):
    cap = cv2.VideoCapture(0)
    
    # Set mediapipe model 
    while cap.isOpened():

        # Read feed
        ret, frame = cap.read()
        
        # Show to screen
        _, buffer = cv2.imencode('.jpg', frame)
        frame_base64 = base64.b64encode(buffer).decode('utf-8')

        frame_data = {
            'image': frame_base64
        }

        await websocket.send(json.dumps(frame_data))


    cap.release()


start_server = websockets.serve(send_frames, "localhost", 8765)

asyncio.get_event_loop().run_until_complete(start_server)
asyncio.get_event_loop().run_forever()