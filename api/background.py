import asyncio
import json
import logging
import multiprocessing
from contextlib import contextmanager
from datetime import datetime

from api.process import rewards
from core.util import format_datetime
from env import settings

spawn = multiprocessing.get_context('spawn')
logger = logging.getLogger(__name__)


def safe_async_method(fn):
    async def wrapper(*args, **kwargs):
        try:
            await fn(*args, **kwargs)
        except Exception as e:
            logging.error(f'Error in `{fn.__name__}(*{args}, **{kwargs})`: {e}', exc_info=True)
    return wrapper


@safe_async_method
async def resend_failed_rewards() -> None:
    if not settings.resend_failed_rewards:
        return

    while True:
        res = await rewards.resend_all_failed_rewards()

        if res['sent_count'] == 0 and res['error_count'] == 0:
            logger.info('No failed rewards to resend.')
            break

        with open(f'resent_rewards_{format_datetime(datetime.now())}.json', 'w') as f:
            json.dump(res, f, indent=4)


def run_background() -> None:
    logger.info('Running background tasks.')

    async def tasks():
        await asyncio.gather(
            resend_failed_rewards()
        )

    asyncio.run(tasks())


@contextmanager
def start_bg_tasks() -> None:
    proc = spawn.Process(target=run_background)
    proc.start()
    logger.info(f'STARTED BG TASKS: {proc}')
    try:
        yield proc
    finally:
        proc.terminate()
        proc.join()
