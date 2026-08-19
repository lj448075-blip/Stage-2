from fastapi import APIRouter

from app.api.v1 import auth, users, contracts, reviews, templates, orders, ai_chat, analytics, admin, subscriptions

api_router = APIRouter(prefix="/api/v1")

api_router.include_router(auth.router, prefix="/auth", tags=["Auth"])
api_router.include_router(users.router, prefix="/users", tags=["Users"])
api_router.include_router(contracts.router, prefix="/contracts", tags=["Contracts"])
api_router.include_router(reviews.router, prefix="/reviews", tags=["Reviews"])
api_router.include_router(templates.router, prefix="/templates", tags=["Templates"])
api_router.include_router(orders.router, prefix="/orders", tags=["Orders"])
api_router.include_router(ai_chat.router, prefix="/ai-chat", tags=["AI Chat"])
api_router.include_router(analytics.router, prefix="/analytics", tags=["Analytics"])
api_router.include_router(admin.router, prefix="/admin", tags=["Admin"])
api_router.include_router(subscriptions.router, prefix="/subscriptions", tags=["Subscriptions"])
