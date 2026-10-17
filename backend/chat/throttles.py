from rest_framework.throttling import AnonRateThrottle


class ChatBurstThrottle(AnonRateThrottle):
    scope = 'chat_burst'


class ChatHourlyThrottle(AnonRateThrottle):
    scope = 'chat_hourly'
