"""Bounded AMI transport. One serialized, persistent connection per application process.

No CLI Command, shell, configuration writes or arbitrary action proxy is exposed.
"""
import asyncio
import contextlib
import secrets
import ssl

READ_ACTIONS = {
    "CoreShowChannels": "CoreShowChannelsComplete",
    "PJSIPShowEndpoints": "EndpointListComplete",
    "SIPpeers": "PeerlistComplete",
    "QueueStatus": "QueueStatusComplete",
}
WRITE_ACTIONS = {"Originate", "BlindTransfer", "Hangup"}
WRITE_FIELDS = {
    "Originate": {"Channel", "Context", "Exten", "Priority", "CallerID", "Timeout", "Async"},
    "BlindTransfer": {"Channel", "Context", "Exten"},
    "Hangup": {"Channel"},
}


class AMIError(Exception):
    """An explicit rejection. Its raw message must not be sent to a browser."""


def encode_frame(fields):
    parts = []
    for key, value in fields.items():
        value = str(value)
        if not key.isascii() or not key.isalnum() or len(value) > 1024 or any(c in value for c in "\r\n\x00"):
            raise ValueError("Invalid AMI header")
        parts.append(f"{key}: {value}\r\n")
    return ("".join(parts) + "\r\n").encode("utf-8")


def parse_frame(raw):
    if len(raw) > 65536:
        raise ValueError("AMI frame too large")
    result = {}
    for line in raw.decode("utf-8", errors="replace").split("\r\n"):
        key, sep, value = line.partition(":")
        if sep:
            result[key.strip()] = value.strip()
    return result


class AMIClient:
    def __init__(self, cfg):
        self.cfg = cfg
        self.reader = self.writer = None
        self.lock = asyncio.Lock()

    async def close(self):
        writer, self.writer, self.reader = self.writer, None, None
        if writer:
            writer.close()
            with contextlib.suppress(Exception):
                await asyncio.wait_for(writer.wait_closed(), 1)

    async def _read(self):
        return parse_frame(await self.reader.readuntil(b"\r\n\r\n"))

    async def _connect(self):
        tls = None
        if self.cfg.ami_tls:
            tls = ssl.create_default_context(cafile=self.cfg.ami_ca or None)
        self.reader, self.writer = await asyncio.wait_for(
            asyncio.open_connection(self.cfg.ami_host, self.cfg.ami_port, ssl=tls, limit=65536), 4)
        greeting = await asyncio.wait_for(self.reader.readline(), 4)
        if not greeting.startswith(b"Asterisk Call Manager/"):
            raise AMIError("Invalid AMI greeting")
        await self._exchange("Login", {"Username": self.cfg.ami_user, "Secret": self.cfg.ami_secret, "Events": "off"})

    async def _exchange(self, action, fields, complete=None):
        action_id = secrets.token_hex(12)
        self.writer.write(encode_frame({"Action": action, "ActionID": action_id, **fields}))
        await self.writer.drain()
        events, count, budget = [], 0, 0
        while True:
            frame = await self._read()
            count += 1
            budget += sum(len(k) + len(v) for k, v in frame.items())
            if count > 10000 or budget > 8 * 1024 * 1024:
                raise AMIError("AMI action exceeded event limit")
            if frame.get("ActionID") != action_id:
                continue
            if frame.get("Response") == "Error":
                raise AMIError("AMI rejected action")
            if frame.get("Response") == "Success" and not complete:
                return frame
            if frame.get("Event") == complete or (complete and frame.get("EventList") == "Complete"):
                return events
            if "Event" in frame:
                events.append(frame)

    async def action(self, action, **fields):
        if action not in READ_ACTIONS and action not in WRITE_ACTIONS:
            raise ValueError("Action is not allowlisted")
        if not set(fields).issubset(WRITE_FIELDS.get(action, set())):
            raise ValueError("AMI fields are not allowlisted")
        # Validate before opening a network connection.
        encode_frame({"Action": action, **fields})
        async with self.lock:
            try:
                async with asyncio.timeout(8):
                    if self.writer is None or self.writer.is_closing():
                        await self._connect()
                    return await self._exchange(action, fields, READ_ACTIONS.get(action))
            except AMIError:
                # A rejected action has a complete response; the connection is reusable.
                # A rejected login must not leave an unauthenticated socket reusable.
                await self.close()
                raise
            except BaseException:
                await self.close()
                raise
