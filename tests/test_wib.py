import math
import unittest

from google.protobuf.message import DecodeError

from dune_dscs.emulator.protocols._generated import wib_pb2 as pb
from dune_dscs.emulator.wib import (
    DEAD_READING,
    DEAD_SECONDS,
    SPIKE_SECONDS,
    SPIKE_VOLTS,
    Wib,
)


class WibTests(unittest.IsolatedAsyncioTestCase):
    async def request(self, model, request, response_type):
        command = pb.Command()
        command.cmd.Pack(request)
        return response_type.FromString(await model.reply(command.SerializeToString()))

    async def recovered_0v9_after(self, model, seconds):
        model.started -= seconds
        sensors = await self.request(model, pb.GetSensors(), pb.GetSensors.Sensors)
        self.assertEqual(sensors.ltc2991_48_voltages[3], 0.9)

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
        request.fembs.add(enabled=True, gain=3)
        request.fembs.add(enabled=False)
        request.fembs.add(enabled=True)
        response = await self.request(model, request, pb.Status)
        self.assertTrue(response.success)
        self.assertEqual(model.config, request)
        status = await self.request(model, pb.GetFEMBStatus(), pb.GetFEMBStatus.FEMBStatus)
        self.assertEqual(list(status.femb_power), [True, False, True, False])

    async def test_bad_request_then_raw_sensor_reply(self):
        model = Wib()
        self.assertEqual(await model.reply(b'\xff'), b'')
        # The reply is Sensors itself, without an Any or Command wrapper.
        sensors = await self.request(model, pb.GetSensors(), pb.GetSensors.Sensors)
        self.assertEqual(sensors.ad7414_49_temp, 28.0)
        self.assertEqual(len(sensors.ltc2990_4e_voltages), 4)

    async def test_0v9_value_faults(self):
        cases = [
            ("dead", Wib(dead_0v9=0), DEAD_READING, DEAD_SECONDS),
            ("spike", Wib(spike_0v9=0), SPIKE_VOLTS, SPIKE_SECONDS),
        ]
        for name, model, expected, recovery_time in cases:
            with self.subTest(fault=name):
                sensors = await self.request(model, pb.GetSensors(), pb.GetSensors.Sensors)
                self.assertEqual(sensors.ltc2991_48_voltages[3], expected)
                await self.recovered_0v9_after(model, recovery_time+1)

    async def test_0v9_nan_fault(self):
        model = Wib(nan_0v9=0)
        sensors = await self.request(model, pb.GetSensors(), pb.GetSensors.Sensors)
        self.assertTrue(math.isnan(sensors.ltc2991_48_voltages[3]))
        await self.recovered_0v9_after(model, DEAD_SECONDS+1)

    async def test_0v9_missing_fault(self):
        model = Wib(missing_0v9=0)
        sensors = await self.request(model, pb.GetSensors(), pb.GetSensors.Sensors)
        self.assertEqual(len(sensors.ltc2991_48_voltages), 3)
        await self.recovered_0v9_after(model, DEAD_SECONDS+1)

    async def test_garbage_0v9(self):
        model = Wib(garbage_0v9=0)
        sensors = await self.request(model, pb.GetSensors(), pb.GetSensors.Sensors)
        self.assertNotEqual(sensors.ltc2991_48_voltages[3], 0.9)
        await self.recovered_0v9_after(model, DEAD_SECONDS+1)

    async def test_garbage_reply(self):
        model = Wib(garbage_reply=0)
        with self.assertRaises(DecodeError):
            await self.request(model, pb.GetSensors(), pb.GetSensors.Sensors)
        await self.recovered_0v9_after(model, DEAD_SECONDS+1)

