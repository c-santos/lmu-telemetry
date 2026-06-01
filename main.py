import asyncio
import time
from bulb import Bulb, BulbWorker
from pyLMUSharedMemory.lmu_data import (
    SimInfo,
    LMUVehicleTelemetry,
    LMUTelemetryData,
    LMUConstants,
    LMUObjectOut,
)
from pyLMUSharedMemory.lmu_mmap import MMapControl
from concurrent.futures import ThreadPoolExecutor


def telemetry_reader_thread(loop, async_worker):
    """
    Runs in a dedicated OS thread to guarantee unblocked,
    high-frequency polling of the shared memory map.
    """
    try:
        # Instantiate your shared memory plugin wrapper here
        info = MMapControl(LMUConstants.LMU_SHARED_MEMORY_FILE, LMUObjectOut)
        info.create(1)
        info.update()

        if info is None:
            return
        else:
            print("Shared mem map active.")

        # State tracking variables to prevent spamming the queue
        last_limiter_state = 0

        print("[Telemetry] Thread started. Polling shared memory...")

        while True:
            start_time = time.perf_counter()

            is_limiter_on = info.data.telemetry.telemInfo[0].mSpeedLimiter
            print("tick: ", is_limiter_on)

            # 2. State-Change Detection (Edge Triggering)
            if is_limiter_on != last_limiter_state:
                print(is_limiter_on)
                if is_limiter_on:
                    print("[Telemetry] Pit Limiter engaged!")
                    # Thread-safe injection into the async event loop's queue
                    asyncio.run_coroutine_threadsafe(
                        async_worker.queue.put("PIT_ENTER"), loop
                    )
                else:
                    print("[Telemetry] Pit Limiter disengaged!")
                    asyncio.run_coroutine_threadsafe(
                        async_worker.queue.put("PIT_EXIT"), loop
                    )

                last_limiter_state = is_limiter_on

            # 3. Maintain steady polling rate (~60Hz -> ~16ms loop time)
            elapsed = time.perf_counter() - start_time
            sleep_time = max(1 - elapsed, 0)
            time.sleep(sleep_time)
    except Exception as e:
        raise e
    finally:
        info.close()
        print("mmap closed.")


async def main():
    bulb = Bulb()
    bulb_worker = BulbWorker(bulb)

    worker_task = asyncio.create_task(bulb_worker.run())

    current_loop = asyncio.get_running_loop()

    executor = ThreadPoolExecutor(max_workers=1)
    executor.submit(telemetry_reader_thread, current_loop, bulb_worker)

    await asyncio.gather(worker_task)


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("Stopping")
