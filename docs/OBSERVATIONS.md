# Observations — TCP Echo

Every entry below is a real run against the actual `server.py` and `client.py` on this machine (Windows, Python 3.11), with the exact output captured.

---

## 1. Normal round trip — it works

Client piped `hello from the client`, then an empty line to quit.

```
# server (stdout)
[*] Echo server listening on 127.0.0.1:9000
[+] Client connected from ('127.0.0.1', 62423)
[<] Received from ('127.0.0.1', 62423): 'hello from the client'
[-] Client ('127.0.0.1', 62423) disconnected

# client (stdout)
[*] Connected to 127.0.0.1:9000. Type a message, or press Enter to quit.
> [<] echo: 'hello from the client'
> [*] Disconnected.
```

**Observation:** the number in `('127.0.0.1', 62423)` changes on every run. That's the client's **ephemeral port** — the OS picks it automatically. Only the server's port (9000) is fixed.

## 2. Second client hangs

Started the server, connected client 1 (sent `one`), then started client 2 (sent `two`).

```
client2: STILL RUNNING (blocked waiting for echo)
```

Server log showed **only** client 1. Client 2's `connect()` returned successfully, but the server never accepted it.

**Observation:** `server.py` calls `accept()` exactly once, then loops on `recv()`. The OS completes client 2's handshake and parks it in the kernel connection queue (`listen(1)` backlog). No code ever accepts it, so client 2 blocks forever on `recv()` waiting for an echo that will never come. **The program is single-threaded — it does one thing at a time.**

## 3. Connection refused

Ran the client with **no server running** on port 9000.

```
Traceback (most recent call last):
  File "...\tcp-echo\client.py", line 7, in <module>
    client.connect((HOST, PORT))
ConnectionRefusedError: [WinError 10061] No connection could be made
because the target machine actively refused it
```

**Observation:** the OS (not Python) refused the connection. Nothing was listening on port 9000, so the OS sent back a TCP reset and Python surfaced it as `ConnectionRefusedError` (Windows error 10061; on Linux/macOS the code is usually 111). `connect()` raises — the client dies before it can even type a message.

## 4. Port 70000 is invalid

```
OverflowError: bind(): port must be 0-65535.
```

**Observation:** a TCP port is a 16-bit number → max 65535. The OS validates this and raises before we can bind. 0 is technically allowed and asks the OS to pick a free ephemeral port.

## 5. Blank line = quit

The client's `input("> ")` loop treats an empty string as the quit signal and closes the connection. The server's `recv()` then returns `b""`, which Python defines as "the peer closed the connection" — that's why the server can tell a clean disconnect from a message (a real TCP message is never empty).

## 6. Bug hunt: the flaky test (valuable lesson)

The first version of `tests/test_echo.py` was flaky — the echo test randomly failed with `ConnectionResetError: [WinError 10054]`. Two real findings surfaced while chasing it:

- **A probe connection kills the server.** My readiness check connected to the server to see if it was up. The server only calls `accept()` once, so the probe *became* the one accepted client, and when the probe closed, the server saw a disconnect and shut down. Every test after that ran against a dead server. Fix: detect readiness from the server's stdout line instead of opening a connection.
- **Closing the server's stdout pipe crashes it.** I closed the subprocess's stdout pipe after reading the readiness line. The server kept printing to that pipe, and on Windows writing to a pipe whose read end is gone makes the process die mid-echo — which is exactly the 10054 the client saw. Fix: leave the pipes open until the server is killed.

Also observed while diagnosing:

- Connecting to a **closed loopback port takes ~2 seconds** to be refused on this machine (`connect_ex` returned error 10061 after 2.047s) instead of instantly. Something on the system delays the refusal. A test timeout shorter than that turns "refused" into `TimeoutError`. This is environment-specific behavior worth knowing about.

## 7. I ran the experiments myself

Hands-on results from running the real thing:

- **Second client while the first is connected → "empty nothing else."** Client 2 printed `Connected to 127.0.0.1:9000` but typing produced nothing. The OS had completed the handshake and parked client 2 in the kernel queue, but the server never answered the call. Whatever I typed went into a void — the server never read it. This is "on hold forever," and it matches the prediction exactly.
- **Then the connections died with `ConnectionResetError: [WinError 10054]`.** When the server process went away (client 1 closed, so the server exited) while client 2 was still hanging, the OS sent a reset and both sides saw "forcibly closed." Key difference to remember: a **clean hang-up** shows as `disconnected` / empty `recv()`; a **reset** shows as 10054.
- **Port mismatch (client on 9999, server on 9000) → `ConnectionRefusedError: [WinError 10061]`.** "Nothing is listening at that number." Refused (10061) and reset (10054) and hang-forever are three different stages of the same call.

## 8. The fix: thread per client

The server now loops on `accept()` and gives every client its own thread:

```python
while True:
    conn, addr = server.accept()
    thread = threading.Thread(target=handle_client, args=(conn, addr))
    thread.start()
```

Tested: two clients connected at once, each sending messages and getting their own echo back with no cross-talk. **4/4 tests pass.** Client 2 no longer hangs — a real thread sits waiting on its socket while `accept()` keeps answering new calls.

The trade-off to remember: one thread per client is simple and correct, but a thread costs memory and each one takes a turn on the CPU. It's fine for a handful of clients and terrible for thousands — that's why production servers use `select` / event loops instead.

---

## Things to try yourself (and why)

1. Run `python client.py` twice in two terminals while the server is up. Watch the second client hang — that's experiment 2.
2. Change `PORT` in `server.py` to `0`. The server binds to a random port — but then you can't know which one. (Look up how to print the actual bound port with `server.getsockname()`.)
3. Change `PORT` to `80` — it may fail with a permission error because ports < 1024 are privileged.
4. Start the server, connect a client, then press **Ctrl+C** on the server. The client's next `recv()` will fail or return empty — see what the error is.
5. Send a really long message (thousands of characters). `recv(1024)` reads at most 1024 bytes at a time — so the server may echo it in multiple `recv()`/`sendall()` calls. Can you tell from the logs?
