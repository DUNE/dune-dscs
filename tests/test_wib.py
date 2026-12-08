import math
import unittest

from google.protobuf.message import DecodeError

from dune_dscs.emulator.wib import BOARD_0V9, DEAD_SECONDS, SPIKE_VOLTS, Wib
from dune_dscs.emulator.protocols._generated import wib_pb2 as pb
from dune_dscs.emulator.wib import Wib


class WibTests(unittest.IsolatedAsyncioTestCase):
    async def request(self, model, request, response_type):
        command = pb.Command()
        command.cmd.Pack(request)
        return response_type.FromString(await model.reply(command.SerializeToString()))

    async def test_power_readback_and_independent_devices(self):
        first, second = Wib(), Wib()
        response = await self.request(first, pb.PowerWIB(femb0=True), pb.Status)
        self.assertTrue(response.success)
        for model, expected in ((first, [True, False, False, False]), (second, [False] * 4)):
            status = await self.request(model, pb.GetFEMBStatus(), pb.GetFEMBStatus.FEMBStatus)
            self.assertEqual(list(status.femb_power), expected)

    async def test_configuration_readback(self):
        model = Wib()
        request = pb.ConfigureWIB()
        request.fembs.add(enabled=True)
        request.fembs.add(enabled=False)
        request.fembs.add(enabled=True)
        response = await self.request(model, request, pb.Status)
        self.assertTrue(response.success)
        status = await self.request(model, pb.GetFEMBStatus(), pb.GetFEMBStatus.FEMBStatus)
        self.assertEqual(list(status.femb_power), [True, False, True, False])

    async def test_bad_request_then_raw_sensor_reply(self):
        model = Wib()
        self.assertEqual(await model.reply(b'\xff'), b'')
        # The reply is Sensors itself, without an Any or Command wrapper.
        sensors = await self.request(model, pb.GetSensors(), pb.GetSensors.Sensors)
        self.assertEqual(sensors.ad7414_49_temp, 28.0)
        self.assertEqual(len(sensors.ltc2990_4e_voltages), 4)

    async def sensors(self, model):
        return await self.request(model, pb.GetSensors(), pb.GetSensors.Sensors)

    async def test_0v9_faults_start_and_end(self):
        for fault, check in (
            ("spike_0v9", lambda v: self.assertEqual(v[BOARD_0V9], SPIKE_VOLTS)),
            ("dead_0v9", lambda v: self.assertEqual(v[BOARD_0V9], 0.0)),
            ("nan_0v9", lambda v: self.assertTrue(math.isnan(v[BOARD_0V9]))),
            ("missing_0v9", lambda v: self.assertEqual(len(v), BOARD_0V9)),
            ("garbage_0v9", lambda v: self.assertEqual(len(v), 8)),  # value is random; the reply must still parse
        ):
            with self.subTest(fault):
                model = Wib(**{fault: 0})
                check((await self.sensors(model)).ltc2991_48_voltages)
                model.started -= DEAD_SECONDS  # past the fault window
                self.assertEqual((await self.sensors(model)).ltc2991_48_voltages[BOARD_0V9], 0.9)

    async def test_fault_waits_for_its_delay(self):
        model = Wib(dead_0v9=10)
        self.assertEqual((await self.sensors(model)).ltc2991_48_voltages[BOARD_0V9], 0.9)

    async def test_garbage_reply(self):
        model = Wib(garbage_reply=0)
        with self.assertRaises(DecodeError):
            await self.sensors(model)
        model.started -= DEAD_SECONDS
        self.assertEqual(len((await self.sensors(model)).ltc2991_48_voltages), 8)
