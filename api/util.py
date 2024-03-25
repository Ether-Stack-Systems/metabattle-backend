import json
import queue
import uuid
from datetime import datetime
from typing import Generic, TypeVar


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
    return dt.strftime('%Y-%m-%d %H:%M:%S')


def format_dict(data: dict) -> str:
    return json.dumps(data, indent=4, default=str)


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


def annotate_class_fields_str(cls_instance) -> str:
    q = queue.Queue()
    q.put(cls_instance)
    res_str = ''
    while not q.empty():
        cur_cls = q.get()
        res_str += f'\nclass {cur_cls.__name__}:\n'
        for field, field_type in cur_cls.__annotations__.items():
            if hasattr(field_type, '__origin__') and issubclass(field_type.__origin__, list):
                element_type = field_type.__args__[0]
                res_str += f'  {field}: list[{element_type.__name__}]\n'
                if hasattr(element_type, '__annotations__'):
                    q.put(element_type)
            else:
                res_str += f'  {field}: {field_type.__name__}\n'
                if hasattr(field_type, '__annotations__'):
                    q.put(field_type)
    return res_str
