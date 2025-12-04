"""gRPC server for auth token validation — called by the API gateway."""

import logging

import grpc
from grpc import aio

from services.auth.app.config import settings
from services.auth.app.services.auth_service import decode_access_token, get_user_by_id
from shared.database import create_db_engine, create_session_factory

# Generated proto stubs (generated at build time)
from services.auth.app.grpc_server import auth_pb2, auth_pb2_grpc

logger = logging.getLogger(__name__)


class AuthServicer(auth_pb2_grpc.AuthServiceServicer):
    def __init__(self):
        self.engine = create_db_engine(settings.database_url)
        self.session_factory = create_session_factory(self.engine)

    async def ValidateToken(self, request, context):
        payload = decode_access_token(request.token)
        if not payload:
            return auth_pb2.ValidateTokenResponse(
                valid=False, user_id="", email="", role="",
            )
        return auth_pb2.ValidateTokenResponse(
            valid=True,
            user_id=payload["sub"],
            email=payload["email"],
            role=payload["role"],
        )

    async def GetUser(self, request, context):
        async with self.session_factory() as session:
            user = await get_user_by_id(session, request.user_id)
            if not user:
                await context.abort(grpc.StatusCode.NOT_FOUND, "User not found")
            return auth_pb2.UserResponse(
                user_id=str(user.id),
                email=user.email,
                role=user.role,
                created_at=user.created_at.isoformat(),
            )


async def serve(port: int):
    server = aio.server()
    auth_pb2_grpc.add_AuthServiceServicer_to_server(AuthServicer(), server)
    server.add_insecure_port(f"[::]:{port}")
    logger.info("gRPC server starting on port %d", port)
    await server.start()
    return server
