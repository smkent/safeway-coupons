---
title: Clipping coupons
icon: lucide/scissors
---

# Clipping coupons

## Running on a schedule

=== "Standalone"

    A cron daemon can be used to clip coupons on a schedule. Once a day or so is
    recommended.

    Example `crontab`:

    ```sh
    # Run at 2:00 AM each day in your computer's configured time zone
    0 2 * * * /path/to/safeway-coupons
    ```

=== "Docker Compose"

    The container image is designed to run as a service which runs
    safeway-coupons on a schedule. Start the service by running:

    ```sh
    docker compose up -d
    ```

    Debugging information can be viewed in the container log:

    ```sh
    docker compose logs -f
    ```

    Stop the service by running:

    ```sh
    docker compose down
    ```

!!! info

    If the store sign in prompts for a multi-factor authentication (MFA) code
    during a scheduled run,
    [repeat the interactive sign-in process](accounts.md#signing-in)
    to refresh the account's sign in session.

## Options

Options are available to control clipping behavior. For full usage options, run:

=== "Standalone"

    ```sh
    safeway-coupons --help
    ```

=== "Docker Compose"

    ```sh
    docker compose run --rm safeway-coupons --help
    ```

## Selecting specific accounts

By default, safeway-coupons clips coupons for each configured account. To only
run for one or more specific configured accounts, specify each account name with
`-a`/`--account`:

=== "Standalone"

    ```sh
    safeway-coupons -a main-account-name -a other-account-name
    ```

=== "Docker Compose"

    ```sh
    docker compose run --rm safeway-coupons -a main-account-name -a other-account-name
    ```
