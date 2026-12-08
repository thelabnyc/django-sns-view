from collections.abc import Mapping
from copy import deepcopy
from unittest.mock import MagicMock, patch
import json

from django.conf import settings
from django.http import HttpResponse, HttpResponseBase, HttpResponseNotAllowed
from django.test import RequestFactory
from django.test.utils import override_settings

from ..types import Notification
from ..views import SNSEndpoint
from .helpers import SNSBaseTest
from .test_data.notifications import (
    SNS_NOTIFICATION,
    SNS_NOTIFICATION_NO_SUBJECT,
    SNS_SUBSCRIPTION_NOTIFICATION,
    SNS_UNSUBSCRIBE_NOTIFICATION,
)


@override_settings(SNS_VERIFY_CERTIFICATE=False)
class SNSEndpointTestCase(SNSBaseTest):
    def setUp(self) -> None:
        self.factory = RequestFactory()
        self.request = self.factory.post("/")
        self.endpoint = SNSEndpoint.as_view()
        self.request.META["HTTP_X_AMZ_SNS_TOPIC_ARN"] = settings.SNS_STORY_TOPIC_ARN[0]  # type:ignore[misc]
        self.request.META["HTTP_X_AMZ_SNS_MESSAGE_TYPE"] = "Notification"

    def post_payload(self, payload: Mapping[str, object]) -> HttpResponseBase:
        self.request._body = json.dumps(payload).encode()
        return self.endpoint(self.request)

    def assertBadRequest(self, response: HttpResponseBase, body: str) -> None:
        assert isinstance(response, HttpResponse)
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.content.decode("ascii"), body)

    def test_non_post_httpnotallowed(self) -> None:
        """
        Test that GET requests to the endpoint return a
        HttpResponseNotAllowed
        """
        request = self.factory.get("/")
        response = self.endpoint(request)
        self.assertIsInstance(response, HttpResponseNotAllowed)

    @patch.object(
        SNSEndpoint,
        "handle_message",
        lambda _, message, notification: HttpResponse("OK"),
    )
    def test_success(self) -> None:
        """Test a successful request"""
        self.request._body = self.sns_notification.model_dump_json().encode()
        response = self.endpoint(self.request)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.content.decode("ascii"),  # type:ignore[attr-defined]
            "OK",
        )

    @override_settings(
        SNS_TEST_TOPIC_ARN=["arn:aws:sns:us-west-2:123456789012:MyTopic"]
    )
    @patch.object(SNSEndpoint, "topic_settings_key", "SNS_TEST_TOPIC_ARN")
    def test_no_topic_header(self) -> None:
        """Test the results if the request does not have a topic header"""
        request = self.factory.post("/")
        request.META["HTTP_X_AMZ_SNS_MESSAGE_TYPE"] = "Notification"
        request._body = self.sns_notification.model_dump_json().encode()
        response = self.endpoint(request)
        self.assertEqual(response.status_code, 400)
        self.assertEqual(
            response.content.decode("ascii"),  # type:ignore[attr-defined]
            "No TopicArn Header",
        )

    @override_settings(SNS_TEST_TOPIC_ARN=["Diddly Doo"])
    @patch.object(SNSEndpoint, "topic_settings_key", "SNS_TEST_TOPIC_ARN")
    def test_bad_topic(self) -> None:
        """Test the response if the topic does not match the settings"""
        self.request._body = self.sns_notification.model_dump_json().encode()
        response = self.endpoint(self.request)
        self.assertEqual(response.status_code, 400)
        self.assertEqual(
            response.content.decode("ascii"),  # type:ignore[attr-defined]
            "Bad Topic",
        )

    @override_settings(
        SNS_VERIFY_CERTIFICATE=True,
        SNS_TEST_TOPIC_ARN=["arn:aws:sns:us-west-2:123456789012:MyTopic"],
    )
    @patch.object(SNSEndpoint, "topic_settings_key", "SNS_TEST_TOPIC_ARN")
    @patch("django_sns_view.views.confirm_subscription")
    @patch("django_sns_view.views.verify_notification")
    def test_signed_topic_not_allowed(
        self, verify: MagicMock, confirm: MagicMock
    ) -> None:
        """Test an allowed topic in the header with a body from another topic"""
        payloads = (
            SNS_NOTIFICATION,
            SNS_SUBSCRIPTION_NOTIFICATION,
            SNS_UNSUBSCRIBE_NOTIFICATION,
        )
        for payload in payloads:
            with self.subTest(type=payload["Type"]):
                response = self.post_payload(payload)
                self.assertBadRequest(response, "Bad Topic")
        verify.assert_not_called()
        confirm.assert_not_called()

    @override_settings(SNS_TEST_TOPIC_ARN=[SNS_NOTIFICATION["TopicArn"]])
    @patch.object(SNSEndpoint, "topic_settings_key", "SNS_TEST_TOPIC_ARN")
    @patch.object(SNSEndpoint, "handle_message")
    def test_signed_topic_allowed(self, mock: MagicMock) -> None:
        """Test a topic that is allowed in both the header and the body"""
        self.request.META["HTTP_X_AMZ_SNS_TOPIC_ARN"] = SNS_NOTIFICATION["TopicArn"]
        response = self.post_payload(SNS_NOTIFICATION)
        self.assertEqual(response.status_code, 200)
        mock.assert_called_once()

    @override_settings(SNS_VERIFY_CERTIFICATE=True)
    @patch.object(SNSEndpoint, "handle_message")
    @patch("django_sns_view.utils.requests.get")
    @patch("django_sns_view.utils.get_x509_cert")
    def test_signature_verified(
        self, get_cert: MagicMock, get: MagicMock, handle: MagicMock
    ) -> None:
        """Test messages signed with the test certificate"""
        get_cert.return_value = self.x509_cert
        get.return_value.status_code = 200
        cases = (
            (SNS_NOTIFICATION, "OK"),
            (SNS_NOTIFICATION_NO_SUBJECT, "OK"),
            (SNS_SUBSCRIPTION_NOTIFICATION, "OK"),
            (SNS_UNSUBSCRIBE_NOTIFICATION, "UnsubscribeConfirmation Not Handled"),
        )
        for payload, body in cases:
            with self.subTest(type=payload["Type"]):
                response = self.post_payload(payload)
                assert isinstance(response, HttpResponse)
                self.assertEqual(response.status_code, 200)
                self.assertEqual(response.content.decode("ascii"), body)
        self.assertEqual(handle.call_count, 2)
        get.assert_called_once()

    @patch.object(SNSEndpoint, "handle_message")
    @patch("django_sns_view.utils.requests.get")
    def test_signature_version_1(self, get: MagicMock, handle: MagicMock) -> None:
        """Test that SHA-1 signed messages are refused, with or without verification"""
        payloads = (
            SNS_NOTIFICATION,
            SNS_SUBSCRIPTION_NOTIFICATION,
            SNS_UNSUBSCRIBE_NOTIFICATION,
        )
        for verify in (True, False):
            for payload in payloads:
                with (
                    self.subTest(verify=verify, type=payload["Type"]),
                    self.settings(SNS_VERIFY_CERTIFICATE=verify),
                ):
                    response = self.post_payload({**payload, "SignatureVersion": "1"})
                    self.assertBadRequest(response, "Invalid payload")
        get.assert_not_called()
        handle.assert_not_called()

    @override_settings(SNS_VERIFY_CERTIFICATE=True)
    @patch.object(SNSEndpoint, "handle_message")
    @patch("django_sns_view.utils.get_x509_cert")
    def test_tampered_message(self, get_cert: MagicMock, handle: MagicMock) -> None:
        """Test a message changed after it was signed"""
        get_cert.return_value = self.x509_cert
        response = self.post_payload({**SNS_NOTIFICATION, "Message": "tampered"})
        self.assertBadRequest(response, "Improper Signature")
        handle.assert_not_called()

    def test_invalid_notification_json(self) -> None:
        """Test if the notification does not have a JSON body"""
        self.request._body = b"This Is Not JSON"
        response = self.endpoint(self.request)
        self.assertEqual(response.status_code, 400)
        self.assertEqual(
            response.content.decode("ascii"),  # type:ignore[attr-defined]
            "Invalid payload",
        )

    def test_bad_certificate_url(self) -> None:
        """Test an unknown certificate hostname"""
        notification = deepcopy(SNS_NOTIFICATION)
        notification["SigningCertURL"] = "https://baddomain.com/cert.pem"
        self.request._body = json.dumps(notification).encode()
        response = self.endpoint(self.request)
        self.assertEqual(response.status_code, 400)
        self.assertEqual(
            response.content.decode("ascii"),  # type:ignore[attr-defined]
            "Improper Certificate Location",
        )

    def test_look_alike_certificate_hosts(self) -> None:
        """Test hosts that only resemble the SNS host"""
        for host in ("sns-a-amazonaws.com", "evil.example.sns-x-amazonaws.com"):
            with self.subTest(host=host):
                notification = deepcopy(SNS_NOTIFICATION)
                notification["SigningCertURL"] = f"https://{host}/cert.pem"
                response = self.post_payload(notification)
                self.assertBadRequest(response, "Improper Certificate Location")

    def test_http_certificate_url(self) -> None:
        """Test that the certificate URL must use https"""
        notification = deepcopy(SNS_NOTIFICATION)
        notification["SigningCertURL"] = str(notification["SigningCertURL"]).replace(
            "https://", "http://"
        )
        response = self.post_payload(notification)
        self.assertBadRequest(response, "Invalid payload")

    @patch("django_sns_view.views.confirm_subscription")
    def test_http_subscribe_url(self, mock: MagicMock) -> None:
        """Test that the subscribe URL must use https"""
        for payload in (SNS_SUBSCRIPTION_NOTIFICATION, SNS_UNSUBSCRIBE_NOTIFICATION):
            with self.subTest(type=payload["Type"]):
                message = deepcopy(payload)
                message["SubscribeURL"] = str(message["SubscribeURL"]).replace(
                    "https://", "http://"
                )
                response = self.post_payload(message)
                self.assertBadRequest(response, "Invalid payload")
        mock.assert_not_called()

    @patch.object(SNSEndpoint, "handle_message")
    def test_china_region_certificate_host(self, mock: MagicMock) -> None:
        """Test a certificate host in an AWS China region"""
        notification = deepcopy(SNS_NOTIFICATION)
        notification["SigningCertURL"] = (
            "https://sns.cn-north-1.amazonaws.com.cn/SimpleNotificationService-0.pem"
        )
        response = self.post_payload(notification)
        self.assertEqual(response.status_code, 200)
        mock.assert_called_once()

    @override_settings(SNS_CERT_DOMAIN_REGEX=r"\.example\.com$")
    @patch.object(SNSEndpoint, "handle_message")
    def test_custom_certificate_host_pattern(self, mock: MagicMock) -> None:
        """Test that a custom pattern replaces the default"""
        notification = deepcopy(SNS_NOTIFICATION)
        notification["SigningCertURL"] = "https://sns.example.com/cert.pem"
        self.assertEqual(self.post_payload(notification).status_code, 200)

        response = self.post_payload(SNS_NOTIFICATION)
        self.assertBadRequest(response, "Improper Certificate Location")
        mock.assert_called_once()

    @patch("django_sns_view.views.confirm_subscription")
    def test_confirm_subscription_called(self, mock: MagicMock) -> None:
        """
        Test that confirm_subscription is called when sns
        sends a SubscriptionConfirmation notification
        """
        mock.return_value = "Confirmed"
        self.request.META["HTTP_X_AMZ_SNS_MESSAGE_TYPE"] = "SubscriptionConfirmation"
        self.request._body = self.sns_confirmation.model_dump_json().encode()
        response = self.endpoint(self.request)
        self.assertTrue(mock.called)
        self.assertEqual(response, "Confirmed")

    def test_unsubscribe_confirmation_not_handled(self) -> None:
        """Test that an unsubscribe notification is properly ignored"""
        self.request.META["HTTP_X_AMZ_SNS_MESSAGE_TYPE"] = "UnsubscribeConfirmation"
        self.request._body = self.sns_unsubscribe.model_dump_json().encode()
        response = self.endpoint(self.request)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.content.decode("ascii"),  # type:ignore[attr-defined]
            "UnsubscribeConfirmation Not Handled",
        )

    @patch.object(SNSEndpoint, "handle_message")
    def test_handle_message_sucessfully_called(self, mock: MagicMock) -> None:
        """
        Test that the handle message method is called successfully,
        and that it has the right arguments passed.
        """
        mock.return_value = True
        self.request._body = self.sns_notification.model_dump_json().encode()
        response = self.endpoint(self.request)
        mock.assert_called_once_with(
            SNS_NOTIFICATION.get("Message"),
            Notification.model_validate(SNS_NOTIFICATION),
        )
        self.assertEqual(response.status_code, 200)
