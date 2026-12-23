import asyncio
import copy
import hashlib
import time
from datetime import datetime, timezone

from .ami import AMIClient, AMIError
from .config import EXTENSION


def seconds(value):
    try:
        parts = str(value).split(":")
        return max(0, min(864000, sum(int(x) * 60 ** i for i, x in enumerate(reversed(parts)))))
    except ValueError:
        return 0


def number(value):
    try:
        return max(0, min(10**9, int(float(value))))
    except (ValueError, TypeError, OverflowError):
        return 0


def identity(frame):
    return hashlib.sha256((frame.get("Uniqueid", "") + "|" + frame.get("Channel", "")).encode()).hexdigest()[:24]


def channel_extension(channel):
    tech, _, rest = channel.partition("/")
    endpoint = rest.rsplit("-", 1)[0]
    return endpoint if tech in ("PJSIP", "SIP") and EXTENSION.fullmatch(endpoint) else ""


def normalize(cfg, endpoints, channels, queue_events):
    devices = {}
    for event in endpoints:
        key = event.get("ObjectName", event.get("Object", ""))
        if not key:
            continue
        status = event.get("DeviceState", event.get("Status", "")).lower()
        state = "unknown" if not status or "unmonitored" in status else "available"
        if any(word in status for word in ("unavailable", "unreachable", "unknown", "invalid")):
            state = "offline"
        if "ring" in status:
            state = "ringing"
        elif status not in ("not in use", "not_inuse") and any(word in status for word in ("inuse", "in use", "busy")):
            state = "busy"
        devices[key] = {"state": state, "technology": "PJSIP" if event.get("Event") == "EndpointList" else "SIP"}
    inventory = cfg.extensions or [{"id": key, "name": f"داخلی {key}", "group": "داخلی‌ها"}
                                    for key in devices if EXTENSION.fullmatch(key)]
    extensions = []
    for entry in inventory:
        device = devices.get(entry["id"], {"state": "unknown", "technology": entry.get("technology", "PJSIP")})
        extensions.append({"id": entry["id"], "name": entry.get("name", entry["id"]),
                           "group": entry.get("group", "داخلی‌ها"), **device, "peer": "", "duration": 0})
    by_id = {entry["id"]: entry for entry in extensions}
    calls = []
    for event in channels:
        if event.get("Event") != "CoreShowChannel":
            continue
        owner = channel_extension(event.get("Channel", ""))
        state = "ringing" if "ring" in event.get("ChannelStateDesc", "").lower() else "busy"
        peer = event.get("ConnectedLineNum", "")
        if peer in ("", "<unknown>"):
            peer = event.get("Exten", "")
        elapsed = seconds(event.get("Duration", "0"))
        if owner in by_id:
            by_id[owner].update(state=state, peer=peer[:64], duration=elapsed)
        calls.append({"id": identity(event), "extension": owner,
                      "caller": event.get("CallerIDNum", "")[:64], "peer": peer[:64],
                      "state": state, "duration": elapsed,
                      "bridge": event.get("BridgeId", "")[:80]})
    queues = {}
    for event in queue_events:
        queue = event.get("Queue", "")
        if not queue:
            continue
        item = queues.setdefault(queue, {"id": queue, "name": f"صف {queue}", "waiting": 0,
                                         "answered": 0, "abandoned": 0, "hold": 0, "members": [], "callers": []})
        if event.get("Event") == "QueueParams":
            item.update(waiting=number(event.get("Calls")), answered=number(event.get("Completed")),
                        abandoned=number(event.get("Abandoned")), hold=number(event.get("Holdtime")))
        if event.get("Event") == "QueueMember":
            item["members"].append({"name": event.get("Name", "")[:80],
                                     "paused": event.get("Paused") == "1", "status": event.get("Status", "")})
        if event.get("Event") == "QueueEntry":
            item["callers"].append({"caller": event.get("CallerIDNum", "")[:64],
                                     "wait": number(event.get("Wait")), "position": number(event.get("Position"))})
    trunks = [{"id": entry["id"], "name": entry.get("name", entry["id"]),
               "state": devices.get(entry["id"], {}).get("state", "unknown")}
              for entry in cfg.trunks]
    return {"extensions": sorted(extensions, key=lambda x: int(x["id"])), "calls": calls,
            "queues": list(queues.values()), "trunks": trunks}


class PBX:
    def __init__(self, cfg):
        self.cfg = cfg
        self.ami = AMIClient(cfg)
        self.lock = asyncio.Lock()
        self.updated = 0
        self.connected = False
        self.warnings = []
        self.data = {"extensions": [], "calls": [], "queues": [], "trunks": []}

    async def refresh(self):
        async with self.lock:
            endpoints, warnings, successful_drivers = [], [], 0
            inventory = self.cfg.extensions + self.cfg.trunks
            drivers = {e.get("technology", "PJSIP") for e in inventory} if inventory else {"PJSIP", "SIP"}
            for technology, action in (("PJSIP", "PJSIPShowEndpoints"), ("SIP", "SIPpeers")):
                if technology not in drivers:
                    continue
                try:
                    endpoints.extend(await self.ami.action(action))
                    successful_drivers += 1
                except AMIError:
                    if inventory:
                        warnings.append(action + " unavailable")
            if not successful_drivers:
                raise AMIError("No supported endpoint driver")
            channels = await self.ami.action("CoreShowChannels")
            try:
                queues = await self.ami.action("QueueStatus")
            except AMIError:
                queues = []
                warnings.append("QueueStatus unavailable")
            self.data = normalize(self.cfg, endpoints, channels, queues)
            self.warnings = warnings
            self.updated, self.connected = time.time(), True

    async def run(self):
        failures = 0
        while True:
            try:
                await self.refresh()
                failures = 0
            except (AMIError, OSError, ValueError, TimeoutError, asyncio.IncompleteReadError, asyncio.LimitOverrunError):
                self.connected = False
                failures += 1
            await asyncio.sleep(min(30, self.cfg.poll_interval * max(1, failures)))

    def snapshot(self):
        age = time.time() - self.updated if self.updated else None
        return {**copy.deepcopy(self.data), "mode": "live", "connected": self.connected,
                "stale": age is None or age > 10, "age": round(age, 1) if age is not None else None,
                "updated_at": datetime.fromtimestamp(self.updated, timezone.utc).isoformat() if self.updated else None,
                "warnings": self.warnings, "controls_enabled": self.cfg.controls_enabled}

    async def control(self, user, action, target, call_id):
        inventory = {item["id"]: item for item in self.cfg.extensions}
        async with self.lock:
            if action == "dial":
                source = user["extension"]
                if source not in inventory or target not in inventory or source == target:
                    raise ValueError("invalid_extension")
                technology = inventory[source].get("technology", "PJSIP")
                await self.ami.action("Originate", Channel=f"{technology}/{source}",
                                      Context="abrin-panel-internal", Exten=target, Priority=1,
                                      CallerID=source, Timeout=25000, Async="true")
                return
            # Resolve opaque IDs from a fresh AMI inventory, never accept a browser channel name.
            channels = await self.ami.action("CoreShowChannels")
            row = next((c for c in channels if c.get("Event") == "CoreShowChannel" and identity(c) == call_id), None)
            if not row:
                raise ValueError("call_ended")
            owner = channel_extension(row.get("Channel", ""))
            if user["role"] != "admin" and (not owner or owner != user["extension"]):
                raise PermissionError("not_your_call")
            if action == "hangup":
                await self.ami.action("Hangup", Channel=row["Channel"])
            elif action == "transfer":
                if target not in inventory:
                    raise ValueError("invalid_extension")
                await self.ami.action("BlindTransfer", Channel=row["Channel"],
                                      Context="abrin-panel-internal", Exten=target)
            else:
                raise ValueError("invalid_action")


class DemoPBX:
    """Synthetic only. Never opens AMI and never accepts call controls."""
    def __init__(self, cfg):
        self.cfg = cfg
        self.started = time.time()

    async def run(self):
        await asyncio.Event().wait()

    def snapshot(self):
        names = ["پذیرش", "مدیریت", "پیمان ابراهیم‌پور", "فروش یک", "فروش دو", "فروش سه",
                 "حسابداری", "امور مالی", "پشتیبانی یک", "پشتیبانی دو", "شبکه و زیرساخت", "اتاق جلسه",
                 "انبار", "تدارکات", "منابع انسانی", "دبیرخانه"]
        groups = ["مدیریت", "مدیریت", "مدیریت", "فروش", "فروش", "فروش", "مالی", "مالی",
                  "پشتیبانی", "پشتیبانی", "پشتیبانی", "مدیریت", "عملیات", "عملیات", "عملیات", "عملیات"]
        states = ["ringing", "available", "busy", "busy", "available", "available", "available", "offline",
                  "busy", "available", "available", "available", "offline", "available", "available", "available"]
        elapsed = int(time.time() - self.started)
        extensions = [{"id": str(201+i), "name": name, "group": groups[i], "state": states[i],
                       "technology": "PJSIP", "peer": "02100000000" if states[i] in ("busy", "ringing") else "",
                       "duration": 62 + elapsed if states[i] == "busy" else 0} for i, name in enumerate(names)]
        calls = [{"id": "demo-"+e["id"], "extension": e["id"], "caller": e["peer"], "peer": e["id"],
                  "state": e["state"], "duration": e["duration"], "bridge": ""}
                 for e in extensions if e["state"] in ("busy", "ringing")]
        queues = [{"id": "600", "name": "فروش و مشاوره", "waiting": 2, "answered": 128, "abandoned": 7, "hold": 24,
                   "members": [{"name": "فروش یک", "paused": False}, {"name": "فروش دو", "paused": False},
                               {"name": "فروش سه", "paused": True}],
                   "callers": [{"caller": "02100000000", "wait": 46, "position": 1},
                               {"caller": "09120000000", "wait": 18, "position": 2}]},
                  {"id": "601", "name": "پشتیبانی فنی", "waiting": 0, "answered": 86, "abandoned": 3, "hold": 12,
                   "members": [{"name": "پشتیبانی یک", "paused": False}, {"name": "پشتیبانی دو", "paused": False}],
                   "callers": []}]
        return {"extensions": extensions, "calls": calls, "queues": queues,
                "trunks": [{"id": "asiatech", "name": "آسیاتک", "state": "available"},
                           {"id": "tci", "name": "مخابرات", "state": "available"}],
                "mode": "demo", "connected": True, "stale": False, "age": 0,
                "updated_at": datetime.now(timezone.utc).isoformat(), "warnings": [], "controls_enabled": False}
