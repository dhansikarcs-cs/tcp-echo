import os
import socket
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SERVER = ROOT / "server.py"
HOST = "127.0.0.1"
PORT = 9000


class EchoServerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # The server only accepts ONE connection, so readiness is detected via
        # stdout ("listening" line) instead of a probe connection, which would
        # consume the single accept() and shut the server down.
        env = dict(os.environ)
        env["PYTHONUNBUFFERED"] = "1"
        cls.proc = subprocess.Popen(
            [sys.executable, "-u", str(SERVER)],
            cwd=ROOT,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            env=env,
        )
        line = cls.proc.stdout.readline()
        if b"listening" not in line:
            cls.proc.kill()
            raise RuntimeError(
                f"server did not start; first line was: {line!r} "
                f"stderr: {cls.proc.stderr.read().decode(errors='replace')}"
            )

    @classmethod
    def tearDownClass(cls):
        cls.proc.kill()
        cls.proc.wait()
        cls.proc.stdout.close()
        cls.proc.stderr.close()

    def recv_exact(self, sock, n):
        chunks = []
        remaining = n
        while remaining > 0:
            chunk = sock.recv(remaining)
            if not chunk:
                break
            chunks.append(chunk)
            remaining -= len(chunk)
        return b"".join(chunks)

    def test_echo_session(self):
        # One connection, multiple messages, then clean disconnect.
        # On this machine the OS can delay the connection-refused response by
        # ~2s, so a generous timeout is used.
        sock = socket.create_connection((HOST, PORT), timeout=4)
        sock.settimeout(4)
        try:
            for msg in (b"one", b"two", b"three"):
                sock.sendall(msg)
                self.assertEqual(self.recv_exact(sock, len(msg)), msg)
        finally:
            sock.close()

    def test_two_clients_echo_independently(self):
        # The point of the threaded server: two clients at once, each getting
        # their own echo back with no cross-talk.
        a = socket.create_connection((HOST, PORT), timeout=4)
        b = socket.create_connection((HOST, PORT), timeout=4)
        try:
            for sock in (a, b):
                sock.settimeout(4)
            a.sendall(b"from-a")
            self.assertEqual(self.recv_exact(a, 6), b"from-a")
            b.sendall(b"from-b")
            self.assertEqual(self.recv_exact(b, 6), b"from-b")
            a.sendall(b"again-a")
            self.assertEqual(self.recv_exact(a, 7), b"again-a")
        finally:
            a.close()
            b.close()

    def test_connection_refused_when_no_server(self):
        # Grab a free port by binding and closing, then try to connect.
        probe = socket.socket()
        try:
            probe.bind((HOST, 0))
            free_port = probe.getsockname()[1]
        finally:
            probe.close()
        with self.assertRaises(ConnectionRefusedError):
            socket.create_connection((HOST, free_port), timeout=4)

    def test_invalid_port_rejected(self):
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        try:
            with self.assertRaises(OverflowError):
                sock.bind((HOST, 70000))
        finally:
            sock.close()


if __name__ == "__main__":
    unittest.main()
