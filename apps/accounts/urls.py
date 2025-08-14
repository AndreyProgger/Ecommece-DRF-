from django.urls import path
from rest_framework_simplejwt.views import TokenRefreshView, TokenVerifyView

from apps.accounts.views import RegisterAPIView, MyTokenObtainPairView

urlpatterns = [
    path('', RegisterAPIView.as_view(), name='registration'),
    path('token/', MyTokenObtainPairView.as_view(), name='token_obtain_pair'),
    path('token/refresh/', TokenRefreshView.as_view(), name='token_refresh'),  # Этот URL предназначен для обновления
    # токена доступа (access token) с помощью refresh
    # token.TokenRefreshView.as_view() это стандартное представление из rest_framework-simplejwt для обновления токенов.
    # Оно принимает refresh token и возвращает новый access token.
    path('token/verify/', TokenVerifyView.as_view(), name='token_verify'),  # Этот URL предназначен для проверки
    # действительности токена доступа (access token).TokenVerifyView.as_view() это стандартное представление из
    # rest_framework-simplejwt для проверки токенов. Оно принимает access token и возвращает информацию о его
    # действительности.
]