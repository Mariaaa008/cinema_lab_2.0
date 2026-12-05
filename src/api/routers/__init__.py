from src.api.routers.auth import router as auth_router
from src.api.routers.bookings import router as bookings_router
from src.api.routers.halls import router as halls_router
from src.api.routers.movies import router as movies_router
from src.api.routers.screenings import router as screenings_router

api_routers = [auth_router, movies_router, halls_router, screenings_router, bookings_router]

__all__ = ["api_routers"]
