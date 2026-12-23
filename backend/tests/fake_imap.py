"""A small IMAP server on localhost: enough of RFC 3501 for the inbox reader, and it records every command it gets."""
import re
import socketserver
import threading
from datetime import datetime, timezone


class FakeIMAP:
    def __init__(self, password="abcdabcdabcdabcd"):
        self.password, self.messages, self.commands, self.uidvalidity = password, [], [], 7
        outer = self

        class H(socketserver.StreamRequestHandler):
            def handle(self):
                self.wfile.write(b"* OK fake ready\r\n")
                while line := self.rfile.readline():
                    tag, _, rest = line.decode().strip().partition(" ")
                    cmd = rest.split(" ")[0].upper()
                    outer.commands.append(re.sub(r'(LOGIN "[^"]*") .*', r"\1 ***", rest))
                    if not outer.reply(self.wfile, tag, cmd, rest): return

        class S(socketserver.ThreadingTCPServer):
            daemon_threads, allow_reuse_address = True, True
        self.server = S(("127.0.0.1", 0), H)
        self.port = self.server.server_address[1]
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

    def add(self, raw, when=None):
        uid = self.messages[-1][0] + 1 if self.messages else 101
        self.messages.append((uid, raw if isinstance(raw, bytes) else raw.replace("\n", "\r\n").encode(), when or datetime.now(timezone.utc)))
        return uid

    def close(self):
        self.server.shutdown(); self.server.server_close()

    def reply(self, w, tag, cmd, rest):
        ok = lambda t="done": w.write(f"{tag} OK {t}\r\n".encode())
        if cmd == "CAPABILITY": w.write(b"* CAPABILITY IMAP4rev1\r\n"); ok()
        elif cmd == "LOGIN":
            if rest.endswith(f'"{self.password}"'): ok()
            else: w.write(f"{tag} NO [AUTHENTICATIONFAILED] Invalid credentials\r\n".encode())
        elif cmd == "EXAMINE":
            if '"INBOX"' not in rest: w.write(f"{tag} NO no such folder\r\n".encode())
            else:
                w.write(f"* {len(self.messages)} EXISTS\r\n* OK [UIDVALIDITY {self.uidvalidity}] ok\r\n".encode()); ok("[READ-ONLY] opened")
        elif cmd == "LOGOUT": w.write(b"* BYE bye\r\n"); ok(); return False
        elif rest.upper().startswith("UID SEARCH"):
            m = re.search(r"UID (\d+):\*", rest)
            uids = [u for u, _, _ in self.messages]
            if m: uids = [u for u in uids if u >= int(m[1])] or uids[-1:]         # as real servers do
            w.write(("* SEARCH " + " ".join(map(str, uids)) + "\r\n").encode()); ok()
        elif rest.upper().startswith("UID FETCH"):
            want = {int(x) for x in rest.split(" ")[2].split(",")}
            for n, (uid, raw, when) in enumerate(self.messages, 1):
                if uid not in want: continue
                head = "HEADER.FIELDS" in rest
                data = raw.split(b"\r\n\r\n")[0] + b"\r\n\r\n" if head else raw
                w.write(f'* {n} FETCH (UID {uid} INTERNALDATE "{when:%d-%b-%Y %H:%M:%S +0000}" BODY[] {{{len(data)}}}\r\n'.encode() + data + b")\r\n")
            ok()
        else: w.write(f"{tag} BAD unexpected\r\n".encode())
        return True


def mail(sender, subject, text, mid=None, ics=None):
    head = f"From: {sender}\nTo: me@example.com\nSubject: {subject}\nMessage-ID: <{mid or abs(hash((sender, subject, text)))}@test>\nMIME-Version: 1.0\n"
    if not ics: return head + f"Content-Type: text/plain; charset=utf-8\n\n{text}\n"
    return head + ('Content-Type: multipart/mixed; boundary="b"\n\n--b\nContent-Type: text/plain; charset=utf-8\n\n' + text
                   + "\n--b\nContent-Type: text/calendar; method=REQUEST; charset=utf-8\n\n" + ics + "\n--b--\n")
