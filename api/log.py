import logging

from airtable import Airtable

from env import settings


airtable = Airtable(settings.airtable_base_id, settings.airtable_api_key)
logger = logging.getLogger(__name__)


def log_airtable(columns: dict[str, str]) -> None:
    if not settings.log_to_airtable:
        return

    try:
        airtable.create(settings.airtable_table_name, columns)
    except Exception as e:
        logger.error(f'Failed to log to Airtable: {e}\nData: {columns}', exc_info=True)
