from typing import Annotated, Literal
import uuid

import pydantic

type HttpsUrl = Annotated[
    pydantic.HttpUrl, pydantic.UrlConstraints(allowed_schemes=["https"])
]


class BaseSNSPayload(pydantic.BaseModel):
    MessageId: uuid.UUID
    TopicArn: str
    Message: str
    # This must be left as a string and not parsed into datetime so that
    # signature calculation still works
    Timestamp: str
    SignatureVersion: Literal["2"]
    Signature: pydantic.Base64Bytes
    SigningCertURL: HttpsUrl


class SubscriptionConfirmation(BaseSNSPayload):
    Type: Literal["SubscriptionConfirmation"]
    Token: str
    SubscribeURL: HttpsUrl


class UnsubscribeConfirmation(BaseSNSPayload):
    Type: Literal["UnsubscribeConfirmation"]
    Token: str
    SubscribeURL: HttpsUrl


class Notification(BaseSNSPayload):
    Type: Literal["Notification"]
    Subject: str | None = None
    UnsubscribeURL: pydantic.HttpUrl


type AnySNSPayload = SubscriptionConfirmation | UnsubscribeConfirmation | Notification


class SNSPayload(pydantic.RootModel[AnySNSPayload]):
    root: AnySNSPayload = pydantic.Field(discriminator="Type")
