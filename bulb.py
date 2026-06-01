import asyncio
import os
from dotenv import load_dotenv
from kasa import Credentials, Device, Discover, Module


class Bulb:
    def __init__(self):
        load_dotenv()

        self.username = os.getenv("KASA_USERNAME")
        self.password = os.getenv("KASA_PASSWORD")
        self.device_ip = os.getenv("KASA_DEVICE_IP")

        if not self.username or not self.password or not self.device_ip:
            raise Exception(
                "Error: missing values in .env file (KASA_USERNAME, KASA_PASSWORD, KASA_DEVICE_IP)"
            )

        self.cred = Credentials(username=self.username, password=self.password)

    async def connect(self):
        device = await Discover.discover_single(
            host=self.device_ip, credentials=self.cred
        )

        if device is None:
            print("Error: Could not discover the Kasa device.")
            return
        else:
            print("Connected to ", device.model)

        config_dict = device.config
        device = await Device.connect(config=config_dict)
        return

    async def set_color(self, hue, sat, vibrance):
        try:
            device = await Discover.discover_single(
                host=self.device_ip, credentials=self.cred
            )

            if device is None:
                print("Error: Could not discover the Kasa device.")
                return
            else:
                print("Connected to ", device.model)

            config_dict = device.config
            device = await Device.connect(config=config_dict)
            light = device.modules[Module.Light]

            if light.has_feature("hsv"):
                await light.set_hsv(hue, sat, vibrance)

        finally:
            if device is not None:
                await device.disconnect()


class BulbWorker:

    def __init__(self, bulb_client: Bulb):
        self.bulb = bulb_client
        self.queue = asyncio.Queue()

    async def run(self):
        """Continuously pulls targets from the queue and updates the bulb."""
        print("[Worker] Async bulb worker started...")
        last_state = None

        while True:
            # Wait for a new command packet from the telemetry thread
            command = await self.queue.get()

            # De-duplicate back-to-back identical commands that hit the queue
            if command == last_state:
                self.queue.task_done()
                continue

            try:
                if command == "PIT_ENTER":
                    await self.bulb.set_color(0, 100, 100)  # Red
                elif command == "PIT_EXIT":
                    await self.bulb.set_color(60, 100, 100)  # White/Normal
            except Exception as e:
                print(f"[Worker Error] Failed to contact bulb: {e}")
            finally:
                last_state = command
                self.queue.task_done()


async def main():
    bulb = Bulb()
    (await bulb.set_color(100, 100, 100))


if __name__ == "__main__":
    asyncio.run(main())
