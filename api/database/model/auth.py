from dataclasses import dataclass, field
from datetime import datetime

from dataclasses_json import dataclass_json

from core.classes.db import BaseEntity
from core.util import get_uuid


@dataclass_json
@dataclass
class AuthVerification(BaseEntity['AuthVerification']):
    algo_address: str
    verification_code: str
    sign_txid: str | None = None
    auth_token: str | None = None

    id: str = field(default_factory=get_uuid)
    created: datetime = field(default_factory=datetime.now)
    updated: datetime = field(default_factory=datetime.now)
