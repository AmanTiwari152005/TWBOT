import base64

from unittest.mock import patch

from django.conf import settings
from django.core.cache import cache
from django.test import TestCase, override_settings
from rest_framework.test import APIRequestFactory

from .models import ChatMessage, UserLead
from .views import ChatAPIView


class ChatThrottlingTests(TestCase):
    def setUp(self):
        cache.clear()
        self.addCleanup(cache.clear)
        self.factory = APIRequestFactory()
        self.clock = self.enterContext(
            patch('rest_framework.throttling.SimpleRateThrottle.timer', return_value=10000.0)
        )
        self.ai = self.enterContext(patch('chat.views.get_ai_response', return_value='Test reply'))
        self.enterContext(patch('chat.views.send_lead_capture_email', return_value=True))
        self.enterContext(patch('chat.views.send_chat_transcript_email', return_value=True))

    def post(self, payload=None, ip='192.0.2.1', **headers):
        request = self.factory.post(
            '/chat/', payload or {'message': 'Hello', 'session_id': 'visitor'},
            format='json', REMOTE_ADDR=ip, **headers,
        )
        return ChatAPIView.as_view()(request)

    def exhaust_burst(self):
        for _ in range(10):
            self.assertEqual(self.post().status_code, 200)

    def test_burst_limit_blocks_before_chat_side_effects(self):
        self.exhaust_burst()
        response = self.post()
        self.assertEqual(response.status_code, 429)
        self.assertEqual(response['Retry-After'], '60')
        self.assertIn('detail', response.data)
        self.assertEqual(ChatMessage.objects.count(), 10)
        self.assertEqual(self.ai.call_count, 10)

    def test_burst_limit_expires(self):
        self.exhaust_burst()
        self.assertEqual(self.post().status_code, 429)
        self.clock.return_value = 10061.0
        self.assertEqual(self.post().status_code, 200)

    def test_hourly_limit_blocks_even_when_burst_limit_is_not_reached(self):
        for index in range(100):
            self.clock.return_value = 10000.0 + index * 10
            self.assertEqual(self.post().status_code, 200)
        self.clock.return_value = 11000.0
        self.assertEqual(self.post().status_code, 429)
        self.assertEqual(ChatMessage.objects.count(), 100)
        self.clock.return_value = 13601.0
        self.assertEqual(self.post().status_code, 200)

    def test_another_ip_has_its_own_allowance(self):
        self.exhaust_burst()
        self.assertEqual(self.post().status_code, 429)
        self.assertEqual(self.post(ip='192.0.2.2').status_code, 200)

    def test_changing_session_does_not_bypass_limit(self):
        self.exhaust_burst()
        response = self.post({'message': 'Hello', 'session_id': 'new-session'})
        self.assertEqual(response.status_code, 429)
        self.assertFalse(UserLead.objects.filter(session_id='new-session').exists())

    def test_limit_also_blocks_lead_capture_and_end_chat(self):
        self.exhaust_burst()
        for action in ['capture_lead', 'end_chat']:
            with self.subTest(action=action):
                response = self.post({
                    'action': action, 'session_id': 'blocked-session',
                    'name': 'Test Visitor', 'phone': '9876543210',
                })
                self.assertEqual(response.status_code, 429)
        self.assertFalse(UserLead.objects.filter(session_id='blocked-session').exists())

    def test_untrusted_forwarded_header_does_not_bypass_default_limit(self):
        self.exhaust_burst()
        response = self.post(HTTP_X_FORWARDED_FOR='198.51.100.1')
        self.assertEqual(response.status_code, 429)

    @override_settings(REST_FRAMEWORK={**settings.REST_FRAMEWORK, 'NUM_PROXIES': 1})
    def test_trusted_proxy_keeps_visitors_separate_and_ignores_spoofed_prefix(self):
        for _ in range(10):
            response = self.post(HTTP_X_FORWARDED_FOR='198.51.100.1')
            self.assertEqual(response.status_code, 200)
        response = self.post(HTTP_X_FORWARDED_FOR='203.0.113.1, 198.51.100.1')
        self.assertEqual(response.status_code, 429)
        response = self.post(HTTP_X_FORWARDED_FOR='198.51.100.2')
        self.assertEqual(response.status_code, 200)

    def test_plain_text_beacons_keep_existing_support_and_obey_limit(self):
        request = self.factory.post(
            '/chat/', '{"action":"end_chat","session_id":"beacon-session"}',
            content_type='text/plain;charset=UTF-8', REMOTE_ADDR='192.0.2.1',
        )
        response = ChatAPIView.as_view()(request)
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.data['email_sent'])
        for _ in range(9):
            self.assertEqual(self.post().status_code, 200)
        request = self.factory.post(
            '/chat/', '{"action":"end_chat","session_id":"blocked-beacon"}',
            content_type='text/plain;charset=UTF-8', REMOTE_ADDR='192.0.2.1',
        )
        self.assertEqual(ChatAPIView.as_view()(request).status_code, 429)
        self.assertFalse(UserLead.objects.filter(session_id='blocked-beacon').exists())

    def test_normal_chat_actions_preserve_their_responses(self):
        response = self.post({
            'action': 'capture_lead', 'session_id': 'normal-session',
            'name': 'Test Visitor', 'phone': '9876543210',
        })
        self.assertEqual(response.status_code, 200)
        lead_id = response.data['lead_id']
        self.assertTrue(response.data['lead_completed'])
        self.assertTrue(response.data['lead_notification_sent'])
        response = self.post({'lead_id': lead_id, 'message': 'Hello'})
        self.assertEqual(response.data, {'lead_id': lead_id, 'response': 'Test reply'})
        response = self.post({'lead_id': lead_id, 'action': 'end_chat'})
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.data['email_sent'])
        self.assertTrue(UserLead.objects.get(pk=lead_id).email_sent)


@override_settings(
    RESEND_API_KEY='test-only-key',
    RESEND_FROM_EMAIL='Chatbot <test@example.com>',
    LEAD_NOTIFICATION_EMAIL='team@example.com',
)
class ChatTranscriptIntegrationTests(TestCase):
    def setUp(self):
        cache.clear()
        self.addCleanup(cache.clear)

    def test_submitted_voice_text_uses_existing_chat_and_pdf_email_flow(self):
        from .services import build_pdf_transcript

        factory = APIRequestFactory()

        def post(payload):
            return ChatAPIView.as_view()(factory.post('/chat/', payload, format='json'))

        text = 'I need a website for my bakery.'
        reply = 'We can help with a bakery website.'
        conversation = [{'role': 'user', 'text': text}, {'role': 'bot', 'text': reply}]

        # Only external network boundaries are replaced; PDF and email assembly stay real.
        with patch('chat.services.resend.Emails.send', return_value={'id': 'test-email'}) as email, \
                patch('chat.views.get_ai_response', return_value=reply) as ai, \
                patch('chat.services.build_pdf_transcript', wraps=build_pdf_transcript) as pdf:
            capture = post({
                'action': 'capture_lead', 'session_id': 'voice-session',
                'name': 'Test Visitor', 'phone': '9876543210',
            })
            self.assertEqual(capture.status_code, 200)
            self.assertTrue(capture.data['lead_notification_sent'])
            lead_id = capture.data['lead_id']
            message = post({'lead_id': lead_id, 'message': text})
            self.assertEqual(message.data, {'lead_id': lead_id, 'response': reply})
            self.assertEqual(ChatMessage.objects.get(user_id=lead_id).user_message, text)
            self.assertEqual(ai.call_args.args[1], text)

            ended = post({
                'action': 'end_chat', 'lead_id': lead_id, 'trigger': 'button',
                'conversation': conversation,
            })
            self.assertEqual(ended.status_code, 200)
            self.assertTrue(ended.data['email_sent'])
            self.assertEqual(pdf.call_args.args[1], conversation)
            self.assertEqual(email.call_count, 2)
            transcript_email = email.call_args.args[0]
            self.assertEqual(transcript_email['to'], ['team@example.com'])
            attachment = transcript_email['attachments'][0]
            self.assertTrue(base64.b64decode(attachment['content']).startswith(b'%PDF-'))
            self.assertTrue(UserLead.objects.get(pk=lead_id).email_sent)

            # Repeated end requests retain the existing duplicate-email protection.
            repeated = post({'action': 'end_chat', 'lead_id': lead_id})
            self.assertTrue(repeated.data['duplicate_skipped'])
            self.assertEqual(email.call_count, 2)
