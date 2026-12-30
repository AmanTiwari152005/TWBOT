from rest_framework import serializers


MAX_MESSAGE_LENGTH = 2000
MAX_CONVERSATION_ITEMS = 300


def normalize_phone_number(value):
    """Return an Indian mobile as 10 digits, a Qatar number as +974XXXXXXXX, else ''."""
    cleaned = value.strip()

    if any(character not in '+0123456789 .()-' for character in cleaned):
        return ''

    digits = ''.join(character for character in cleaned if character.isdigit())

    # Qatar needs its country code: 8 bare digits could be a mistyped Indian number.
    qatar = digits.removeprefix('00')
    if qatar.startswith('974') and len(qatar) == 11 and qatar[3] in '34567':
        return f'+{qatar}'
    if qatar.startswith('974') and (cleaned.startswith('+') or digits.startswith('00')):
        return ''

    if digits.startswith('91') and len(digits) == 12:
        digits = digits[2:]

    digits = digits.lstrip('0')

    if len(digits) != 10 or digits[0] not in '6789':
        return ''

    return digits


class ChatRequestSerializer(serializers.Serializer):
    action = serializers.ChoiceField(choices=['message', 'capture_lead', 'end_chat'], default='message')
    lead_id = serializers.IntegerField(required=False, allow_null=True)
    session_id = serializers.CharField(max_length=80)
    name = serializers.CharField(max_length=120, required=False, allow_blank=True)
    phone = serializers.CharField(max_length=40, required=False, allow_blank=True)
    business_type = serializers.CharField(max_length=160, required=False, allow_blank=True)
    message = serializers.CharField(max_length=MAX_MESSAGE_LENGTH, required=False, allow_blank=True)
    conversation = serializers.ListField(
        required=False, child=serializers.DictField(), allow_empty=True, max_length=MAX_CONVERSATION_ITEMS
    )
    trigger = serializers.CharField(max_length=40, required=False, allow_blank=True)

    def validate(self, attrs):
        action = attrs.get('action', 'message')

        # These reach email subjects and the AI instructions, so keep them to a single line.
        for field in ('name', 'business_type'):
            if field in attrs:
                attrs[field] = ' '.join(attrs[field].split())

        phone = attrs.get('phone', '').strip()

        if action == 'message' and not attrs.get('message', '').strip():
            raise serializers.ValidationError({'message': 'Message is required.'})

        if phone:
            normalized_phone = normalize_phone_number(phone)

            if not normalized_phone:
                raise serializers.ValidationError({'phone': 'Please enter a valid Indian number, or a Qatar number starting with +974.'})

            attrs['phone'] = normalized_phone

        return attrs
