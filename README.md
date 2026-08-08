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
4. The client sends bytes; the server reads them and sends them back.
5. The client closes the connection; the server's `recv()` returns empty bytes, which means "the other side disconnected".

## Architecture

![TCP echo architecture](docs/architecture.svg)

```mermaid
sequenceDiagram
    participant C as Client (client.py)
    participant S as Server (server.py)

    S->>S: socket() + bind() + listen()
    C->>S: connect() → TCP handshake
    S->>S: accept() → new connection
    C->>S: sendall(b"hello")
    S->>S: recv(1024) → b"hello"
    S-->>C: sendall(b"hello")
    C->>C: recv(1024) → b"hello"
    C->>S: close()
    S->>S: recv(1024) → b"" (disconnect detected)
```

**The key limitation, observed live:** the server calls `accept()` exactly once. While one client is connected, a second client's `connect()` succeeds at the OS level but the server never accepts it — so it sits in the kernel's connection queue and hangs waiting for an echo that never comes. See `docs/OBSERVATIONS.md`.

## Features

- Echo server that accepts one client and echoes each message back.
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
- connection refused when nothing is listening on the port
- invalid port rejection (`bind` fails above 65535)

All results are real — latest run: **3 tests, 3 passed** (see the project's commit history and `docs/OBSERVATIONS.md`).

## Results / Observations

Everything below was observed by actually running the system, not guessed:

| Experiment | What happened |
|---|---|
| Client sends `hello`, server echoes it | Round trip works; both sides log the exchange. |
| Second client connects while first is active | Second client's `connect()` succeeds at the OS level but it **hangs forever** — the server never calls `accept()` again. |
| Client connects with no server running | `ConnectionRefusedError: [WinError 10061]` — the OS actively refused the connection. |
| Server binds to port `70000` | `OverflowError: bind(): port must be 0-65535.` — port numbers are 16-bit. |
| Client's random local port (e.g. `58725`) | Server sees `('127.0.0.1', 62423)` — the client gets an ephemeral port; only the server's 9000 is fixed. |

Full detail: [docs/OBSERVATIONS.md](docs/OBSERVATIONS.md).

## Limitations

- Handles only **one client at a time** — a second client hangs. This is by design for the learning version; concurrency is the natural next step.
- No authentication or encryption — anything on the port can talk.
- `127.0.0.1` is loopback only; other machines can't reach it (which is exactly what we want for a learning lab).
- `recv(1024)` can return partial messages in the general case (fine for a learning project).

## Future Work

- Handle multiple clients concurrently (threads or `select`).
- Turn it into a real relay chat server.
- Add a config file / CLI arguments for host and port.
- Protocol framing so messages don't get split across `recv()` calls.
- Measure round-trip latency.

## License

MIT — see [LICENSE](LICENSE).
