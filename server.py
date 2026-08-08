import socket
import threading

HOST = "127.0.0.1"
PORT = 9000


def handle_client(conn, addr):
    print(f"[+] Client connected from {addr}")
    while True:
        data = conn.recv(1024)
        if not data:
            print(f"[-] Client {addr} disconnected")
            break
        print(f"[<] Received from {addr}: {data.decode()!r}")
        conn.sendall(data)
    conn.close()


def main():
    server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    server.bind((HOST, PORT))
    server.listen(5)
    print(f"[*] Echo server listening on {HOST}:{PORT}")

    while True:
        conn, addr = server.accept()
        thread = threading.Thread(target=handle_client, args=(conn, addr))
        thread.start()


if __name__ == "__main__":
    main()
