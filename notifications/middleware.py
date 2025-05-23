import jwt
from urllib.parse import parse_qs
from django.contrib.auth.models import AnonymousUser
from django.conf import settings
from django.contrib.auth import get_user_model
from channels.middleware import BaseMiddleware
from asgiref.sync import sync_to_async
from users.utils import decode_token

User = get_user_model()


class WebSocketJWTAuthMiddleware(BaseMiddleware):
    async def __call__(self, scope, receive, send):
        # Extract token from query string
        query_string = parse_qs(scope["query_string"].decode())
        token = query_string.get("token", [None])[0]

        if token:
            try:
                # Remove 'Bearer ' prefix if present
                if token.startswith('Bearer '):
                    token = token[7:]

                scope["user"] = await self.get_user_from_token(token)
                print(
                    f"User authenticated: {scope['user'].id if not isinstance(scope['user'], AnonymousUser) else 'Anonymous'}"
                )
            except Exception as e:
                print(f"Token authentication error: {str(e)}")
                scope["user"] = AnonymousUser()
        else:
            print("No token provided in WebSocket connection")
            scope["user"] = AnonymousUser()

        if isinstance(scope["user"], AnonymousUser):
            print("Authentication failed, closing WebSocket connection")
            await send({"type": "websocket.close", "code": 4003})
            return

        return await super().__call__(scope, receive, send)

    @sync_to_async
    def get_user_from_token(self, token):
        try:
            payload = decode_token(token)
            user_id = payload.get("id")
            if not user_id:
                print("No user ID in token payload")
                return AnonymousUser()

            user = User.objects.get(id=user_id)
            print(f"User found: {user.id}")
            return user
        except jwt.ExpiredSignatureError:
            print("Token expired")
            return AnonymousUser()
        except jwt.DecodeError:
            print("Token decode error")
            return AnonymousUser()
        except User.DoesNotExist:
            print(f"User does not exist")
            return AnonymousUser()
        except Exception as e:
            print(f"Unexpected error: {str(e)}")
            return AnonymousUser()
