import asyncio
import websockets
import random

# We will use a dictionary to keep track of the hearts our script manages
# It will store our custom ID and the game's unique ID (UID)
# e.g., {"ai_heart_1": 10, "ai_heart_2": 11}
managed_hearts = {}
pending_spawns = []

# YENI: Her kalbin mevcut hedefini (sağ/sol) saklamak için bir sözlük.
# This new dictionary will store the current target ("right" or "left") for each heart.
heart_targets = {}

async def send_spawn_command(websocket, x, y, custom_id, color_str):
    """Sends the command to create a heart and notes the pending spawn."""
    # Add this heart's info to a list of hearts we're waiting for the game to create
    pending_spawns.append({"custom_id": custom_id, "color": color_str})
    command = f"spawn_heart;{x};{y}"
    print(f"SENT: {command}")
    await websocket.send(command)

async def send_configure_command(websocket, uid, custom_id, color_str):
    """Sends the command to configure a heart that was just created."""
    command = f"configure_heart;{uid};{custom_id};{color_str}"
    print(f"SENT: {command}")
    await websocket.send(command)

async def send_move_command(websocket, custom_id, x, y):
    """Sends a command to move a specific heart."""
    command = f"move_heart;{custom_id};{x};{y}"
    await websocket.send(command)

async def message_handler(websocket):
    """Listens for and processes all messages from the game."""
    global managed_hearts, pending_spawns, heart_targets
    async for message in websocket:
        print(f"RECEIVED: {message}")
        parts = message.split(';')
        event_type = parts[0]

        if event_type == "heart_created" and pending_spawns:
            # The game created a heart we requested
            uid = int(parts[1])
            # Get the info from the oldest pending spawn request
            spawn_info = pending_spawns.pop(0)
            custom_id = spawn_info["custom_id"]
            color = spawn_info["color"]
            
            # Now send the command to configure it
            await send_configure_command(websocket, uid, custom_id, color)
            managed_hearts[custom_id] = uid
            print(f"Heart configured: {custom_id} is UID {uid}")

        elif event_type == "heart_died":
            custom_id = parts[1]
            if custom_id in managed_hearts:
                print(f"Heart {custom_id} was destroyed.")
                del managed_hearts[custom_id]
                # GÜNCELLEME: Kalp yok olduğunda, hedef listesinden de sil.
                # UPDATE: When a heart is destroyed, remove it from the target list as well.
                if custom_id in heart_targets:
                    del heart_targets[custom_id]
        
        elif event_type == "game_over":
            print("GAME OVER received. All hearts destroyed.")
            managed_hearts.clear()
            heart_targets.clear()

async def logic_handler(websocket):
    """Runs the main AI logic loop."""
    # --- SPAWN INITIAL HEARTS ---
    await send_spawn_command(websocket, 300, 350, "ai_heart_1", "0,0,255") # Blue
    await asyncio.sleep(0.5) # Stagger the spawn requests
    await send_spawn_command(websocket, 350, 350, "ai_heart_2", "255,0,255") # Magenta
    
    # --- MAIN AI LOOP (GÜNCELLENDİ / UPDATED) ---
    # Hareketin sınırlarını belirleyelim
    x_left = 250
    x_right = 450
    y_pos = 350 # Y pozisyonunu sabit tutalım

    while True:
        try:
            active_hearts = list(managed_hearts.keys())
            
            if active_hearts:
                for heart_id in active_hearts:
                    # Eğer kalp için bir hedef belirlenmemişse, başlangıç hedefini "sağ" yap.
                    if heart_id not in heart_targets:
                        heart_targets[heart_id] = "right"

                    # Mevcut hedefe göre yeni hedefi belirle ve komut gönder.
                    if heart_targets[heart_id] == "right":
                        # Sağa gitmesini söyle ve bir sonraki hedefi "sol" olarak ayarla.
                        print(f"Moving {heart_id} to the RIGHT.")
                        await send_move_command(websocket, heart_id, x_right, y_pos)
                        heart_targets[heart_id] = "left"
                    else: # Hedef "left" ise
                        # Sola gitmesini söyle ve bir sonraki hedefi "sağ" olarak ayarla.
                        print(f"Moving {heart_id} to the LEFT.")
                        await send_move_command(websocket, heart_id, x_left, y_pos)
                        heart_targets[heart_id] = "right"
            
            # Kalplerin hareket etmesi için yeterli zaman tanı.
            await asyncio.sleep(2) 
        except websockets.exceptions.ConnectionClosed:
            break # Exit the loop if connection is closed

async def game_session_handler(websocket):
    """Manages the game session, running the logic and message handlers together."""
    print("--- Game Connected ---")
    
    await asyncio.gather(
        message_handler(websocket),
        logic_handler(websocket)
    )
    print("--- Game Disconnected ---")

async def main():
    """Starts the WebSocket server."""
    async with websockets.serve(game_session_handler, "localhost", 8765):
        print("Final server is running on ws://localhost:8765")
        await asyncio.Future()  # Run forever

if __name__ == "__main__":
    asyncio.run(main())