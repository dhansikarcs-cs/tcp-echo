import socket

HOST = "127.0.0.1"
PORT = 9000

client = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
client.connect((HOST, PORT))
print(f"[*] Connected to {HOST}:{PORT}. Type a message, or press Enter to quit.")

while True:
    msg = input("> ")
    if not msg:
        break
    client.sendall(msg.encode())
    reply = client.recv(1024)
    print(f"[<] echo: {reply.decode()!r}")

client.close()
print("[*] Disconnected.")
