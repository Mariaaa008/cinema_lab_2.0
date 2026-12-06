from dataclasses import dataclass, field
from datetime import datetime

# Бизнес-правило: за одну покупку можно взять не больше 10 мест.
MAX_SEATS_PER_BOOKING = 10


@dataclass
class Booking:
    id: int | None
    user_id: int
    screening_id: int
    seats: list[str]
    qr_code: str
    created_at: datetime = field(default_factory=datetime.now)
