import ipaddress

from django.conf import settings
from rest_framework.throttling import AnonRateThrottle


class ClientIPThrottle(AnonRateThrottle):
    """Counts each visitor by the edge-provided IP when configured, else DRF's default."""

    def get_ident(self, request):
        if settings.CLIENT_IP_HEADER:
            try:
                return str(ipaddress.ip_address(request.headers.get(settings.CLIENT_IP_HEADER, '').strip()))
            except ValueError:
                pass

        return super().get_ident(request)


class ChatBurstThrottle(ClientIPThrottle):
    scope = 'chat_burst'


class ChatHourlyThrottle(ClientIPThrottle):
    scope = 'chat_hourly'
