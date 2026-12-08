# Changes

## v0.5.0 (2026-12-08)

### BREAKING CHANGE

- messages signed with SignatureVersion 1 are refused.
Topics must set SignatureVersion to 2.

### Fix

- address review (#38819)
- refuse SNS signature version 1 (#38819)

## v0.4.1 (2026-12-08)

### Fix

- address review (#38819)
- require https for SubscribeURL in unsubscribe confirmations too (#38819)
- add a timeout and refuse redirects when fetching from SNS (#38819)
- check the topic allowlist against the signed TopicArn (#38819)
- require https for SigningCertURL and SubscribeURL (#38819)
- anchor the default SNS host pattern for both fetched URLs (#38819)
- **deps**: update dependency cryptography to >=51.0.1
- **deps**: lock cryptography 51.0.0, past the minimum release age
- **deps**: update dependency cryptography to v51
- **deps**: update dependency pydantic to >=2.14.4,<3.0.0
- **deps**: update dependency pydantic to >=2.14.3,<3.0.0
- **deps**: update dependency pydantic to >=2.14.2,<3.0.0

## v0.4.0 (2026-10-30)

### Feat

- test Django 6.0 and 6.1, drop Django 4.2 and 5.1
- support Python 3.15 and drop Python 3.12
- support Python 3.14

### Fix

- **deps**: update dependency pydantic to >=2.14.1,<3.0.0
- **deps**: update dependency pydantic to >=2.14.0,<3.0.0
- **deps**: update dependency cryptography to >=50.0.2
- **deps**: update dependency pydantic to >=2.13.5,<3.0.0
- **deps**: update dependency cryptography to >=50.0.1
- **deps**: update dependency cryptography to >=50.0.0
- **deps**: update dependency cryptography to >=49.0.0
- **deps**: update dependency cryptography to >=48.0.1
- **deps**: update dependency requests to >=2.34.2
- **deps**: update dependency requests to >=2.34.1
- **deps**: update dependency requests to >=2.34.0
- **deps**: update dependency pydantic to >=2.13.4,<3.0.0
- **deps**: update dependency cryptography to >=48.0.0
- **deps**: update dependency cryptography to >=47.0.0
- **deps**: update dependency pydantic to >=2.13.3,<3.0.0
- **deps**: update dependency pydantic to >=2.13.2,<3.0.0
- **deps**: update dependency pydantic to >=2.13.1,<3.0.0
- **deps**: update dependency pydantic to >=2.13.0,<3.0.0
- **deps**: update dependency cryptography to >=46.0.7
- **deps**: update dependency requests to >=2.33.1
- **deps**: update dependency cryptography to >=46.0.6
- **deps**: update dependency requests to >=2.33.0
- **deps**: update dependency cryptography to >=46.0.5
- **deps**: update dependency cryptography to >=46.0.4
- **deps**: update dependency django to >=5.2
- **deps**: update dependency pydantic to >=2.12.5,<3.0.0
- **deps**: update dependency pydantic to >=2.12.4,<3.0.0
- **deps**: update dependency pydantic to >=2.12.3,<3.0.0
- **deps**: update dependency cryptography to >=46.0.3
- **deps**: update dependency pydantic to >=2.12.2,<3.0.0
- **deps**: update dependency pydantic to >=2.12.0,<3.0.0
- **deps**: update dependency pydantic to >=2.11.10,<3.0.0
- **deps**: update dependency cryptography to >=46.0.2
- **deps**: update dependency cryptography to >=46.0.1
- **deps**: update dependency pydantic to >=2.11.9,<3.0.0
- **deps**: update dependency pydantic to >=2.11.8,<3.0.0
- **deps**: update dependency cryptography to >=45.0.7
- **deps**: update dependency requests to >=2.32.5
- **deps**: update dependency pydantic to >=2.11.7,<3.0.0
- **deps**: update dependency cryptography to >=45.0.6
- **deps**: update dependency cryptography to >=44.0.3
- prevent renovate from pointing all URLs at gitlab

## v0.3.2 (2025-09-03)

### Fix

- **deps**: update dependency pydantic to >=2.11.3,<3.0.0
- **deps**: update dependency pydantic to >=2.11.2,<3.0.0

### Refactor

- migrate black/flake8 -> ruff
- migrate from poetry -> uv

## v0.3.1 (2025-04-03)

### Fix

- set correct repo urls

## v0.3.0 (2025-04-03)

### Feat

- support Django 5.2. Drop Django 5.0

### Fix

- **deps**: update dependency pydantic to >=2.11.0,<3.0.0

### Refactor

- add pyupgrade / django-upgrade precommit hooks

## v0.2.0 (2025-03-12)

### Feat

- change pkg name to django-sns-view2 for pypi publishing
- migrate from pyOpenSSL to cryptography
- add type annotations
- fork [django-sns-view](https://github.com/deep-c/django-sns-view) to begin bringing it up to date

### Fix

- pin OpenSSL version to fix tests

## v0.1.2 (2018-04-15)
