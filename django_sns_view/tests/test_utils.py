from collections.abc import Mapping
from unittest.mock import MagicMock, patch

from cryptography import x509
from django.test import override_settings
from requests.exceptions import HTTPError
import requests

from ..types import SNSPayload, SubscriptionConfirmation
from ..utils import (
    REQUEST_TIMEOUT_SECONDS,
    confirm_subscription,
    get_x509_cert,
    verify_notification,
)
from .helpers import SNSBaseTest
from .test_data.notifications import (
    SNS_NOTIFICATION,
    SNS_NOTIFICATION_NO_SUBJECT,
    SNS_SUBSCRIPTION_NOTIFICATION,
    SNS_UNSUBSCRIBE_NOTIFICATION,
)


def make_confirmation(subscribe_url: str) -> SubscriptionConfirmation:
    return SubscriptionConfirmation.model_validate(
        {**SNS_SUBSCRIPTION_NOTIFICATION, "SubscribeURL": subscribe_url}
    )


def make_response(status_code: int, content: bytes = b"") -> requests.Response:
    response = requests.Response()
    response.status_code = status_code
    response._content = content
    return response


class VerificationTest(SNSBaseTest):
    def setUp(self) -> None:
        get_x509_cert.cache_clear()
        self.addCleanup(get_x509_cert.cache_clear)

    @patch("django_sns_view.utils.requests.get")
    def test_get_x509_cert(self, mock: MagicMock) -> None:
        """Test the get_pemfile util"""
        mock.return_value = make_response(200, self.pemfile)
        result = get_x509_cert("http://www.fakeurl.com")

        mock.assert_called_with(
            "http://www.fakeurl.com",
            timeout=REQUEST_TIMEOUT_SECONDS,
            allow_redirects=False,
        )
        self.assertIsInstance(result, x509.Certificate)

    @patch("django_sns_view.utils.requests.get")
    def test_bad_keyfile(self, mock: MagicMock) -> None:
        """Test a non-valid keyfile"""
        mock.return_value = make_response(200, b"Not A Certificate")

        with self.assertRaises(ValueError) as context_manager:
            get_x509_cert("http://www.fakeurl.com")

        the_exception = context_manager.exception
        self.assertTrue(the_exception.args[0].startswith("Unable to load PEM file"))

    @patch("django_sns_view.utils.requests.get")
    def test_redirected_keyfile(self, mock: MagicMock) -> None:
        """Test that a redirect is a failed certificate fetch"""
        mock.return_value = make_response(302)
        with self.assertRaises(HTTPError):
            get_x509_cert("https://sns.us-east-1.amazonaws.com/cert.pem")

    @patch("django_sns_view.utils.get_x509_cert")
    def test_verify_notification_with_subject(self, mock: MagicMock) -> None:
        """Test the verification of a valid notification with Subject"""
        mock.return_value = self.x509_cert
        result = verify_notification(self.sns_notification)
        self.assertTrue(result)

    @patch("django_sns_view.utils.get_x509_cert")
    def test_verify_notification_no_subject(self, mock: MagicMock) -> None:
        """Test the verification of a valid notification without Subject"""
        mock.return_value = self.x509_cert
        result = verify_notification(self.sns_notification_no_subject)
        self.assertTrue(result)

    @patch("django_sns_view.utils.get_x509_cert")
    def test_verify_confirmations(self, mock: MagicMock) -> None:
        """Test the verification of valid subscribe and unsubscribe confirmations"""
        mock.return_value = self.x509_cert
        for payload in (self.sns_confirmation, self.sns_unsubscribe):
            with self.subTest(type=payload.Type):
                self.assertTrue(verify_notification(payload))

    @patch("django_sns_view.utils.get_x509_cert")
    def test_verify_tampered_field(self, mock: MagicMock) -> None:
        """Test that changing any signed field fails verification"""
        mock.return_value = self.x509_cert
        cases: tuple[tuple[Mapping[str, object], str, str], ...] = (
            (SNS_NOTIFICATION, "Message", '{"hello": "mars"}'),
            (SNS_NOTIFICATION, "MessageId", "00000000-0000-0000-0000-000000000000"),
            (SNS_NOTIFICATION, "Subject", "Another Subject"),
            (SNS_NOTIFICATION, "Timestamp", "2018-01-07T04:21:12.743Z"),
            (SNS_NOTIFICATION, "TopicArn", "arn:aws:sns:us-east-1:123456789012:other"),
            (SNS_NOTIFICATION_NO_SUBJECT, "Subject", "Added Subject"),
            (SNS_SUBSCRIPTION_NOTIFICATION, "Token", "0123456789abcdef"),
            (
                SNS_SUBSCRIPTION_NOTIFICATION,
                "SubscribeURL",
                "https://sns.us-east-1.amazonaws.com/?Action=ConfirmSubscription",
            ),
            (SNS_UNSUBSCRIBE_NOTIFICATION, "Type", "SubscriptionConfirmation"),
        )
        for sample, field, value in cases:
            with self.subTest(type=sample["Type"], field=field):
                payload = SNSPayload.model_validate({**sample, field: value}).root
                self.assertFalse(verify_notification(payload))


class ConfirmSubscriptionTest(SNSBaseTest):
    @patch("django_sns_view.utils.requests.get")
    def test_successful_confirm_subscription(self, mock: MagicMock) -> None:
        """Test a successful subscription confirmation"""
        mock.return_value = make_response(200)

        response = confirm_subscription(self.sns_confirmation)

        mock.assert_called_with(
            str(self.sns_confirmation.SubscribeURL),
            timeout=REQUEST_TIMEOUT_SECONDS,
            allow_redirects=False,
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.content.decode("ascii"), "OK")

    @patch("django_sns_view.utils.requests.get")
    def test_fail_confirm_subscription(self, mock: MagicMock) -> None:
        """Test a successful subscription confirmation"""
        mock.return_value = make_response(503)

        self.assertRaises(HTTPError, confirm_subscription, self.sns_confirmation)
        mock.assert_called_with(
            str(self.sns_confirmation.SubscribeURL),
            timeout=REQUEST_TIMEOUT_SECONDS,
            allow_redirects=False,
        )

    @patch("django_sns_view.utils.requests.get")
    def test_redirected_confirm_subscription(self, mock: MagicMock) -> None:
        """Test that a redirect is a failed subscription confirmation"""
        mock.return_value = make_response(302)
        self.assertRaises(HTTPError, confirm_subscription, self.sns_confirmation)

    @patch("django_sns_view.utils.requests.get")
    def test_bad_url(self, mock: MagicMock) -> None:
        """Test to make sure an invalid URL isn't requested"""
        hosts = (
            "anon.amazonaws.com",
            "sns-a-amazonaws.com",
            "evil.example.sns-x-amazonaws.com",
        )
        for host in hosts:
            with self.subTest(host=host):
                result = confirm_subscription(make_confirmation(f"https://{host}/"))
                self.assertEqual(result.status_code, 400)
                self.assertEqual(
                    result.content.decode("ascii"), "Improper Subscription Domain"
                )
        mock.assert_not_called()

    @patch("django_sns_view.utils.requests.get")
    def test_china_region_subscribe_host(self, mock: MagicMock) -> None:
        """Test a subscribe host in an AWS China region"""
        url = "https://sns.cn-north-1.amazonaws.com.cn/?Action=ConfirmSubscription"
        mock.return_value = make_response(200)
        result = confirm_subscription(make_confirmation(url))
        self.assertEqual(result.status_code, 200)
        self.assertEqual(mock.call_args.args, (url,))

    @override_settings(SNS_SUBSCRIBE_DOMAIN_REGEX=r"\.example\.com$")
    @patch("django_sns_view.utils.requests.get")
    def test_custom_subscribe_host_pattern(self, mock: MagicMock) -> None:
        """Test that a custom pattern replaces the default"""
        mock.return_value = make_response(200)
        result = confirm_subscription(make_confirmation("https://sns.example.com/"))
        self.assertEqual(result.status_code, 200)

        result = confirm_subscription(self.sns_confirmation)
        self.assertEqual(result.status_code, 400)
        mock.assert_called_once()
