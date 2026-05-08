from __future__ import annotations

from django.contrib.auth import get_user_model
from django.core.mail import send_mail
from django.conf import settings
from rest_framework import generics, status
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.tokens import RefreshToken

from audit.models import AuditLog

from .serializers import (
    LoginSerializer,
    LogoutSerializer,
    PasswordResetConfirmSerializer,
    PasswordResetRequestSerializer,
    RegisterSerializer,
    UserSerializer,
)
from .tokens import (
    EMAIL_CONFIRM_SALT,
    PASSWORD_RESET_SALT,
    confirmation_url,
    make_signed_token,
    password_reset_url,
    read_signed_token,
)

User = get_user_model()


def _request_meta(request) -> dict:
    return {
        "ip": request.META.get("HTTP_X_FORWARDED_FOR", request.META.get("REMOTE_ADDR", "")),
        "user_agent": request.META.get("HTTP_USER_AGENT", ""),
    }


class RegisterView(generics.CreateAPIView):
    serializer_class = RegisterSerializer
    permission_classes = [AllowAny]

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = serializer.save()
        token = make_signed_token(user.id, EMAIL_CONFIRM_SALT)
        confirm_link = confirmation_url(token)
        send_mail(
            subject="Confirm your Perera Lab BioPortal account",
            message=f"Confirm your account by opening this link: {confirm_link}",
            from_email=settings.DEFAULT_FROM_EMAIL,
            recipient_list=[user.email],
            fail_silently=False,
        )
        AuditLog.objects.record(user=user, action="auth.register", request=request, metadata=_request_meta(request))
        payload = {"detail": "Registration received. Please check your email to confirm the account."}
        if settings.EMAIL_WEB_INBOX_URL:
            payload["email_inbox_url"] = settings.EMAIL_WEB_INBOX_URL
            payload["email_delivery_hint"] = "For local Docker testing, open the local email inbox to view the confirmation message."
        elif settings.DEBUG and settings.EMAIL_BACKEND.endswith("console.EmailBackend"):
            payload["email_delivery_hint"] = "Local development is using Django's console email backend; check the backend logs for the confirmation link."
        if settings.DEBUG:
            payload["debug_confirmation_url"] = confirm_link
        return Response(payload, status=status.HTTP_201_CREATED)


class ConfirmEmailView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        token = request.data.get("token", "")
        try:
            user_id = read_signed_token(token, EMAIL_CONFIRM_SALT, max_age_seconds=60 * 60 * 24 * 3)
            user = User.objects.get(id=user_id)
        except Exception:
            return Response({"detail": "Invalid or expired confirmation token."}, status=status.HTTP_400_BAD_REQUEST)
        user.mark_email_verified()
        AuditLog.objects.record(user=user, action="auth.email_confirmed", request=request, metadata=_request_meta(request))
        return Response({"detail": "Email confirmed. You can now sign in."})


class LoginView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        serializer = LoginSerializer(data=request.data, context={"request": request})
        serializer.is_valid(raise_exception=True)
        user = serializer.validated_data["user"]
        refresh = RefreshToken.for_user(user)
        AuditLog.objects.record(user=user, action="auth.login", request=request, metadata=_request_meta(request))
        return Response(
            {
                "access": str(refresh.access_token),
                "refresh": str(refresh),
                "user": UserSerializer(user).data,
            }
        )


class LogoutView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        serializer = LogoutSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            token = RefreshToken(serializer.validated_data["refresh"])
            token.blacklist()
        except Exception:
            return Response({"detail": "Invalid refresh token."}, status=status.HTTP_400_BAD_REQUEST)
        AuditLog.objects.record(user=request.user, action="auth.logout", request=request)
        return Response(status=status.HTTP_204_NO_CONTENT)


class MeView(generics.RetrieveUpdateAPIView):
    serializer_class = UserSerializer
    permission_classes = [IsAuthenticated]

    def get_object(self):
        return self.request.user


class PasswordResetRequestView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        serializer = PasswordResetRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        email = serializer.validated_data["email"].lower()
        user = User.objects.filter(email__iexact=email, is_active=True).first()
        if user:
            token = make_signed_token(user.id, PASSWORD_RESET_SALT)
            send_mail(
                subject="Reset your Perera Lab BioPortal password",
                message=f"Reset your password by opening this link: {password_reset_url(token)}",
                from_email=settings.DEFAULT_FROM_EMAIL,
                recipient_list=[user.email],
                fail_silently=False,
            )
            AuditLog.objects.record(user=user, action="auth.password_reset_requested", request=request, metadata=_request_meta(request))
        payload = {"detail": "If the email exists, a password reset link has been sent."}
        if settings.EMAIL_WEB_INBOX_URL:
            payload["email_inbox_url"] = settings.EMAIL_WEB_INBOX_URL
            payload["email_delivery_hint"] = "For local Docker testing, open the local email inbox to view the reset message."
        elif settings.DEBUG and settings.EMAIL_BACKEND.endswith("console.EmailBackend"):
            payload["email_delivery_hint"] = "Local development is using Django's console email backend; check the backend logs for the reset link."
        return Response(payload)


class PasswordResetConfirmView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        serializer = PasswordResetConfirmSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            user_id = read_signed_token(
                serializer.validated_data["token"],
                PASSWORD_RESET_SALT,
                max_age_seconds=60 * 60,
            )
            user = User.objects.get(id=user_id, is_active=True)
        except Exception:
            return Response({"detail": "Invalid or expired password reset token."}, status=status.HTTP_400_BAD_REQUEST)
        user.set_password(serializer.validated_data["new_password"])
        user.save(update_fields=["password"])
        AuditLog.objects.record(user=user, action="auth.password_reset_confirmed", request=request, metadata=_request_meta(request))
        return Response({"detail": "Password has been reset."})
