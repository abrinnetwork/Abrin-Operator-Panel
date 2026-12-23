import asyncio
import unittest

from abrin_panel.ami import AMIClient, encode_frame, parse_frame
from abrin_panel.config import Settings
from abrin_panel.pbx import PBX, identity, normalize


class AMITests(unittest.IsolatedAsyncioTestCase):
    async def test_real_tcp_frames_action_ids_and_complete_event(self):
        received=[]
        async def handler(reader,writer):
            writer.write(b"Asterisk Call Manager/5.0\r\n")
            await writer.drain()
            try:
                while True:
                    frame=parse_frame(await reader.readuntil(b"\r\n\r\n"))
                    received.append(frame)
                    action_id=frame["ActionID"]
                    writer.write(encode_frame({"Response":"Success","ActionID":action_id}))
                    if frame["Action"]=="CoreShowChannels":
                        writer.write(encode_frame({"Event":"CoreShowChannel","ActionID":"unrelated","Channel":"ignored"}))
                        writer.write(encode_frame({"Event":"CoreShowChannel","ActionID":action_id,"Channel":"PJSIP/201-abcd","Uniqueid":"100.2"}))
                        writer.write(encode_frame({"Event":"CoreShowChannelsComplete","ActionID":action_id}))
                    await writer.drain()
            except asyncio.IncompleteReadError:
                pass
            finally:
                writer.close()
                await writer.wait_closed()
        server=await asyncio.start_server(handler,"127.0.0.1",0)
        cfg=Settings(ami_port=server.sockets[0].getsockname()[1],ami_secret="fixture-only")
        client=AMIClient(cfg)
        try:
            events=await client.action("CoreShowChannels")
            self.assertEqual(len(events),1)
            self.assertEqual(events[0]["Uniqueid"],"100.2")
            await client.action("Hangup",Channel="PJSIP/201-abcd")
            self.assertEqual([x["Action"] for x in received],["Login","CoreShowChannels","Hangup"])
            self.assertEqual(received[0]["Events"],"off")
        finally:
            await client.close()
            server.close()
            await server.wait_closed()

    async def test_transport_rejects_unallowlisted_action_fields_and_crlf(self):
        client=AMIClient(Settings())
        for action,fields in (("Command",{"Command":"core show version"}),
                              ("Hangup",{"Channel":"PJSIP/201\r\nAction: Command"}),
                              ("Hangup",{"Action":"Command"}),
                              ("Originate",{"Application":"System"})):
            with self.assertRaises(ValueError):
                await client.action(action,**fields)
        self.assertIsNone(client.writer)

    async def test_read_only_request_not_retried_on_disconnect(self):
        connections=[]
        async def handler(reader,writer):
            connections.append(1)
            writer.write(b"Asterisk Call Manager/5.0\r\n")
            await writer.drain()
            frame=parse_frame(await reader.readuntil(b"\r\n\r\n"))
            writer.write(encode_frame({"Response":"Success","ActionID":frame["ActionID"]}))
            await writer.drain()
            await reader.readuntil(b"\r\n\r\n")
            writer.close()
            await writer.wait_closed()
        server=await asyncio.start_server(handler,"127.0.0.1",0)
        client=AMIClient(Settings(ami_port=server.sockets[0].getsockname()[1],ami_secret="fixture"))
        try:
            with self.assertRaises(asyncio.IncompleteReadError):
                await client.action("Hangup",Channel="PJSIP/201-a")
            self.assertEqual(len(connections),1)
            self.assertIsNone(client.writer)
        finally:
            await client.close()
            server.close()
            await server.wait_closed()


class FakeAMI:
    def __init__(self):
        self.actions=[]
        self.channels=[{"Event":"CoreShowChannel","Channel":"PJSIP/201-abc","Uniqueid":"1"},
                       {"Event":"CoreShowChannel","Channel":"PJSIP/202-def","Uniqueid":"2"}]

    async def action(self,action,**fields):
        self.actions.append((action,fields))
        if action=="CoreShowChannels":
            return self.channels
        return {"Response":"Success"}


class ControlTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.cfg=Settings(extensions=[{"id":"201"},{"id":"202"}])
        self.pbx=PBX(self.cfg)
        self.pbx.ami=FakeAMI()
        self.operator={"role":"operator","extension":"201"}

    async def test_operator_cannot_control_other_extension(self):
        other=identity(self.pbx.ami.channels[1])
        with self.assertRaises(PermissionError):
            await self.pbx.control(self.operator,"hangup","",other)
        self.assertEqual(len(self.pbx.ami.actions),1)

    async def test_fresh_channels_and_opaque_ids(self):
        own=identity(self.pbx.ami.channels[0])
        await self.pbx.control(self.operator,"hangup","",own)
        self.assertEqual(self.pbx.ami.actions[-1],("Hangup",{"Channel":"PJSIP/201-abc"}))
        self.pbx.ami.channels=[]
        with self.assertRaises(ValueError):
            await self.pbx.control(self.operator,"hangup","",own)

    async def test_transfer_uses_fixed_restricted_context(self):
        own=identity(self.pbx.ami.channels[0])
        await self.pbx.control(self.operator,"transfer","202",own)
        self.assertEqual(self.pbx.ami.actions[-1],("BlindTransfer",{"Channel":"PJSIP/201-abc","Context":"abrin-panel-internal","Exten":"202"}))

    async def test_dial_rejects_external_numbers_feature_codes_and_missing_source(self):
        for target in ("09120000000","*97","202\r\nSecret: x"):
            with self.assertRaises(ValueError):
                await self.pbx.control(self.operator,"dial",target,"")
        with self.assertRaises(ValueError):
            await self.pbx.control({"role":"admin","extension":""},"dial","202","")
        self.assertEqual(self.pbx.ami.actions,[])

    async def test_dial_own_extension_and_only_inventory_destination(self):
        await self.pbx.control(self.operator,"dial","202","")
        action,fields=self.pbx.ami.actions[0]
        self.assertEqual(action,"Originate")
        self.assertEqual(fields["Channel"],"PJSIP/201")
        self.assertEqual(fields["Exten"],"202")
        self.assertEqual(fields["Context"],"abrin-panel-internal")

    def test_normalize_not_in_use_is_available_and_unknown_stays_unknown(self):
        cfg=Settings(extensions=[{"id":"201"},{"id":"202"},{"id":"203"}])
        result=normalize(cfg,[{"Event":"EndpointList","ObjectName":"201","DeviceState":"Not in use"},
                              {"Event":"PeerEntry","ObjectName":"202","Status":"UNKNOWN"}],[],[])
        self.assertEqual([x["state"] for x in result["extensions"]],["available","offline","unknown"])

    def test_stale_snapshot_disables_health(self):
        result=self.pbx.snapshot()
        self.assertTrue(result["stale"])
        self.assertFalse(result["connected"])


if __name__=="__main__":
    unittest.main()
