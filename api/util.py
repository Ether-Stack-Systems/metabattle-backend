import json
import re
import uuid
from datetime import datetime
from typing import Generic, TypeVar, Any


def get_uuid() -> str:
    return str(uuid.uuid4())


def metabattle_id_prefix(entity_name: str) -> str:
    return f'metabattle-{entity_name}'


def entity_id_to_metabattle_id(entity_name: str, entity_id: str) -> str:
    return f'{metabattle_id_prefix(entity_name)}-{entity_id}'


def entity_id_from_metabattle_id(metabattle_id: str) -> str:
    id_parts = metabattle_id.split('-')
    return '-'.join(id_parts[2:])


def format_datetime(dt: datetime) -> str:
    return dt.strftime('%Y-%m-%d-%H:%M:%S')


def format_dict(data: dict) -> str:
    return json.dumps(data, indent=4, default=str)


def dict_get_nested_field(data: dict, *field_names: str) -> Any:
    for field_name in field_names:
        if field_name not in data:
            return None
        data = data[field_name]
    return data


def dict_set_nested_field_and_create(data: dict, value: Any, *field_names: str) -> Any:
    for field_name in field_names[:-1]:
        if field_name not in data:
            data[field_name] = {}
        data = data[field_name]
    data[field_names[-1]] = value


def dict_set_nested_field(data: dict, value: Any, *field_names: str) -> Any:
    for field_name in field_names[:-1]:
        if field_name not in data:
            return None
        data = data[field_name]
    data[field_names[-1]] = value


EntityT = TypeVar('EntityT')


class EnumPro(Generic[EntityT]):
    @classmethod
    def all(cls) -> list[EntityT]:
        return [getattr(cls, attr)
                for attr in dir(cls)
                if not attr.startswith('__')
                and not callable(getattr(cls, attr))
                and not isinstance(getattr(cls, attr), bool)]

    @classmethod
    def by_name(cls, name: str) -> EntityT:
        return getattr(cls, name)


def string_to_snake_case(s: str) -> str:
    return re.sub(r'(?<!^)(?=[A-Z])', '_', s).lower()
