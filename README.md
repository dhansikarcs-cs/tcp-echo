# TCP Echo — Minimal TCP Client/Server

A tiny, zero-dependency TCP echo server and client built with Python's standard library to see what actually happens when two programs talk over a network port.

## Overview

`server.py` listens on `127.0.0.1:9000` and echoes back every message it receives. `client.py` connects to it, sends whatever you type, and prints the reply. Running them side by side shows the full life of a TCP connection: handshake, data exchange, and disconnect.

## Why I Built It

I wanted to answer a simple question with my hands: **what really happens when one program sends bytes to another over a port?** Every bigger thing I want to learn — IoT telemetry, cloud services, security monitoring — sits on top of sockets and TCP, so I started here. The goal was a working system first, then understanding.

## How It Works

1. The server creates a socket, binds it to a port, and listens.
2. The client creates a socket and connects to that address.
3. The OS performs a TCP three-way handshake (`SYN` / `SYN-ACK` / `ACK`).
4. The server loops on `accept()`. Each accepted client gets its **own thread**, so the server can keep answering new clients while older ones are still talking.
5. The client sends bytes; the server reads them and sends them back.
6. The client closes the connection; the server's `recv()` returns empty bytes, which means "the other side disconnected", and that client's thread finishes.

## Architecture

![TCP echo architecture](docs/architecture.svg)

```mermaid
sequenceDiagram
    participant C as Client 1 (client.py)
    participant S as Server (server.py)
    participant C2 as Client 2 (client.py)

    S->>S: socket() + bind() + listen()
    S->>S: loop: accept() → new connection + new thread
    C->>S: connect() → TCP handshake
    C2->>S: connect() → TCP handshake
    S->>S: thread 1 handles client 1
    S->>S: thread 2 handles client 2
    C->>S: sendall(b"hello")
    S-->>C: sendall(b"hello")   (via thread 1)
    C2->>S: sendall(b"hey")
    S-->>C2: sendall(b"hey")    (via thread 2)
    C->>S: close()
    C2->>S: close()
    S->>S: each recv() returns b"" → thread finishes
```

**The lesson we learned live:** the original server called `accept()` exactly once. A second client's `connect()` succeeded at the OS level but the server never accepted it, so it sat in the kernel's connection queue and hung forever. The fix is a **thread per client** — `accept()` keeps running in a loop and hands each new connection to its own thread. Now clients 1 and 2 talk at the same time. See `docs/OBSERVATIONS.md`.

## Features

- Echo server that serves **many clients at once** (one thread per client).
- Interactive client that reads lines from stdin.
- Clean handling of client disconnect (`recv()` returning `b""`).
- Zero third-party dependencies — standard library `socket` only.

## Tech Stack

- Python 3.11 (standard library only)
- `socket` for TCP networking
- `unittest` for tests
- `git` / GitHub for version control

## Installation

Requires Python 3.8+. No packages to install.

```powershell
# no virtual environment or pip install needed
```

## Usage

Open **two terminals** in the project folder.

Terminal 1 — start the server:

```powershell
python server.py
```

Terminal 2 — run the client:

```powershell
python client.py
```

Type a message, press Enter, and you'll see it echoed back. Press Enter on an empty line to quit.

## Example

```
# terminal 1 — server
[*] Echo server listening on 127.0.0.1:9000
[+] Client connected from ('127.0.0.1', 62423)
[<] Received from ('127.0.0.1', 62423): 'hello from the client'
[-] Client ('127.0.0.1', 62423) disconnected

# terminal 2 — client
[*] Connected to 127.0.0.1:9000. Type a message, or press Enter to quit.
> hello from the client
[<] echo: 'hello from the client'
> [*] Disconnected.
```

## Project Structure

```
tcp-echo/
├── server.py            # TCP server: bind, listen, accept, echo loop
├── client.py            # TCP client: connect, send, receive, quit
├── docs/
│   ├── architecture.svg # Visual diagram of the connection lifecycle
│   └── OBSERVATIONS.md  # Experiments run against the real system + results
├── tests/
│   └── test_echo.py     # Automated end-to-end tests (unittest)
└── README.md
```

## Testing

Run:

```powershell
python -m unittest discover -s tests -v
```

The tests launch the real `server.py` as a subprocess and check:

- a full echo session on one connection (multiple messages, then clean disconnect)
- **two clients connected at the same time, each getting their own echo back**
- connection refused when nothing is listening on the port
- invalid port rejection (`bind` fails above 65535)

All results are real — latest run: **4 tests, 4 passed** (see the project's commit history and `docs/OBSERVATIONS.md`).

## Results / Observations

Everything below was observed by actually running the system, not guessed:

| Experiment | What happened |
|---|---|
| Client sends `hello`, server echoes it | Round trip works; both sides log the exchange. |
| Second client connects while first is active | Before the fix: `connect()` succeeded at the OS level but the client **hung forever** — the server never called `accept()` again. After the fix: both clients chat at the same time. |
| Client connects with no server running | `ConnectionRefusedError: [WinError 10061]` — the OS actively refused the connection. |
| Server binds to port `70000` | `OverflowError: bind(): port must be 0-65535.` — port numbers are 16-bit. |
| Client's random local port (e.g. `58725`) | Server sees `('127.0.0.1', 62423)` — the client gets an ephemeral port; only the server's 9000 is fixed. |

Full detail: [docs/OBSERVATIONS.md](docs/OBSERVATIONS.md).

## Limitations

- Thread per client works fine for a handful of clients, but doesn't scale to thousands — each thread costs memory and the OS spends time switching between them. Real high-load servers use an event loop (`select` / `asyncio`) instead.
- No authentication or encryption — anything on the port can talk.
- `127.0.0.1` is loopback only; other machines can't reach it (which is exactly what we want for a learning lab).
- `recv(1024)` can return partial messages in the general case (fine for a learning project).
- The client is still single-threaded: it can't receive while you're typing. Fine for echo, not fine for a real chat.

## Future Work

- Turn it into a real relay chat server (clients broadcast messages to each other).
- Fix message framing so messages don't get split across `recv()` calls.
- Replace threads with `select` / an event loop.
- Add a config file / CLI arguments for host and port.
- Measure round-trip latency.

## License

MIT — see [LICENSE](LICENSE).
