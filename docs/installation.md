---
title: Installation
icon: lucide/cloud-download
---

# Installation

## PyPI package

[![PyPI](https://img.shields.io/pypi/v/safeway-coupons)](https://pypi.org/project/safeway-coupons/)

safeway-coupons is [available on PyPI][project-pypi].

### Prerequisites

Ensure prerequisites are installed:

* [Google Chrome][google-chrome] for store account sign in
  (performed via [patchright][patchright])
* Optional: `sendmail` (for email support)

### Installation

Installation with [`uv`][uv-tool] or [`pipx`][pipx] is recommended:

=== "`uv`"

    ```sh
    uv tool install safeway-coupons
    ```

=== "`pipx`"

    ```sh
    pipx install safeway-coupons
    ```

=== "`pip`"

    ```sh
    pip install safeway-coupons
    ```

## Docker Compose

A Docker container is provided which runs safeway-coupons on a schedule using
`cron`. The schedule may be configured using environment variables.

The container includes [Google Chrome][google-chrome] for store account sign in
(performed via [patchright][patchright]).

### Configuration

Example `compose.yaml`:

```yaml
services:
  safeway-coupons:
    image: ghcr.io/smkent/safeway-coupons:latest
    environment:
      CRON_SCHEDULE: 0 2 * * *  # Run at 2:00 AM UTC each day
      # TZ: Antarctica/McMurdo  # Optional time zone to use instead of UTC
      # SMTPHOST: your.smtp.host  # Optional SMTP host for sending summary emails
      # EXTRA_ARGS: --verbose  # Optional
    restart: unless-stopped
    volumes:
      - ./config:/storage/config:rw
      - state:/storage/state:rw

volumes:
  state:
```

With this example, account configuration is stored at `./config/accounts.toml`.

### Release image tags

Container images are tagged for each corresponding release version.

Two floating tags are provided that track the latest release:

* `latest`: The latest project version release, built at release time. Only
  updated when a new project version is released.
* `latest-auto`: The latest project version release, starting with the `latest`
  release-time build, and then automatically rebuilt on a schedule from the same
  project version tag.

    !!! warning "`latest-auto` images are published automatically"

        `latest-auto` images are intended to provide the latest package versions
        for the browser and system dependencies that may have been released
        upstream since `latest` was built from the latest project version
        release. `latest-auto` images are built automatically on a schedule
        without human review.

        All container image builds test that the browser starts within the image
        before the image is published.


[google-chrome]: https://www.google.com/chrome/
[patchright]: https://github.com/Kaliiiiiiiiii-Vinyzu/patchright-python
[pipx]: https://pipx.pypa.io
[project-pypi]: https://pypi.org/project/safeway-coupons/
[uv-tool]: https://docs.astral.sh/uv/guides/tools/
