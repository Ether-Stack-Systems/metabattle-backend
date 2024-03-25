import asyncio
import json
import logging
import multiprocessing
from contextlib import contextmanager

from api import rewards
from env import settings

spawn = multiprocessing.get_context('spawn')
logger = logging.getLogger(__name__)


async def resend_failed_rewards():
    if settings.resend_failed_rewards:
        res = await rewards.resend_all_failed_rewards()
        with open('resend_failed_rewards.json', 'w') as f:
            json.dump(res, f, indent=4)


def run_background():
    logger.info('Running background tasks.')

    async def tasks():
        await asyncio.gather(
            resend_failed_rewards()
        )

    asyncio.run(tasks())


@contextmanager
def start_bg_tasks():
    proc = spawn.Process(target=run_background)
    proc.start()
    logger.info(f'STARTED BG TASKS: {proc}')
    try:
        yield proc
    finally:
        proc.terminate()
        proc.join()
