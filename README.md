# django-sns-view2

A drop in configurable django view that is used to subscribe and process AWS SNS messages.

This repo is a fork of the (now unmaintained) [django-sns-view](https://pypi.org/project/django-sns-view/) package (see also [deep-c/django-sns-view](https://github.com/deep-c/django-sns-view) on GitHub).

## Installation

```sh
pip install django-sns-view2
```

## Default Django Settings

```py
SNS_CERT_DOMAIN_REGEX = r"^sns\.[a-z0-9-]+\.amazonaws\.com(\.cn)?$"  # Regex the SigningCertURL host must match
SNS_SUBSCRIBE_DOMAIN_REGEX = r"^sns\.[a-z0-9-]+\.amazonaws\.com(\.cn)?$"  # Regex the SubscribeURL host must match before confirming
SNS_VERIFY_CERTIFICATE = True  # Whether to verify signature against certificate
```

Setting `SNS_CERT_DOMAIN_REGEX` or `SNS_SUBSCRIBE_DOMAIN_REGEX` replaces its default pattern. Since the view matches a custom pattern against the URL's host with Python's `re.search`, start it with `^` and end it with `$`—without them, it can match part of a longer host.

`SigningCertURL` and `SubscribeURL` must both use `https`. A message with an `http` URL in either field gets a 400 response with the body `Invalid payload`.

Both outbound requests (downloading the signing certificate from `SigningCertURL` and visiting `SubscribeURL` to confirm a subscription) use a 10-second timeout and do not follow redirects.

`SignatureVersion` must be `"2"` (SNS signature version 2, SHA-256), regardless of `SNS_VERIFY_CERTIFICATE`. A message with any other `SignatureVersion`, such as `1` (SHA-1), gets a 400 response with the body `Invalid payload`. When `SNS_VERIFY_CERTIFICATE` is `True`, the view also verifies the message's SHA-256 signature against the certificate downloaded from `SigningCertURL`.

Amazon SNS topics sign with version 1 by default, so every topic that sends to the view must have its `SignatureVersion` attribute set to `2`. In Terraform, set `signature_version = 2` on the `aws_sns_topic` resource. With the AWS CLI, set `TOPIC_ARN` to the topic's ARN and run:

```sh
aws sns set-topic-attributes --topic-arn "$TOPIC_ARN" --attribute-name SignatureVersion --attribute-value 2
```

## SNSEndpoint Attributes

```py
message_type_header = "HTTP_X_AMZ_SNS_MESSAGE_TYPE"
topic_type_header = "HTTP_X_AMZ_SNS_TOPIC_ARN"
allowed_message_types = [
    "Notification",
    "SubscriptionConfirmation",
    "UnsubscribeConfirmation",
]
cert_domain_settings_key = "SNS_CERT_DOMAIN_REGEX"
sns_verify_settings_key = "SNS_VERIFY_CERTIFICATE"
topic_settings_key = ""  # If you would like to subscribe this endpoint only certain topics, create a setting containing a list of topics that are allowed.
```

When `topic_settings_key` names a setting, the view checks the topic against that setting's list in two places: the `X-Amz-Sns-Topic-Arn` request header and the `TopicArn` field in the message body. A missing header gets a 400 response (`No TopicArn Header`), and a topic not in the list in either place gets a 400 response (`Bad Topic`). The header isn't covered by the SNS signature, so anyone could set it. The `TopicArn` in the body is covered by the signature, so that's the check that counts. The topic check runs before the view downloads any certificate.

### Usage

```py
from django_sns_view.views import SNSEndpoint

class MySNSView(SNSEndpoint):
    # Can override SNSEndpoint attributes outlined above

    def handle_message(self, message, payload):
        # Process the message
```
