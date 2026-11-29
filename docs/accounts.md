---
title: Store accounts
icon: lucide/shopping-cart
---

# Store accounts

Coupons can be clipped for one or more store accounts in a single run across any
supported store brand.

For a full list of account management commands, run:

=== "Standalone"

    ```sh
    safeway-coupons accounts --help
    ```

=== "Docker Compose"

    ```sh
    docker compose run --rm safeway-coupons accounts --help
    ```

## Adding accounts

### Configuration

An account is referred to by a name you choose (similar to a label). Account
names are converted to lower case and may not contain spaces or slashes.

To add a new account, run:

=== "Standalone"

    ```sh
    safeway-coupons accounts add [brand] [account-name] [sign-in-email]
    ```

=== "Docker Compose"

    ```sh
    docker compose run --rm safeway-coupons accounts add [brand] [account-name] [sign-in-email]
    ```

`brand` is one of the supported store brands, such as `albertsons` or `safeway`.
To see the supported `brand` choices, run:

=== "Standalone"

    ```sh
    safeway-coupons brands list
    ```

=== "Docker Compose"

    ```sh
    docker compose run --rm safeway-coupons brands list
    ```

!!! info

    If any of `brand`, `account-name` or `sign-in-email` are omitted, `accounts
    add` prompts for them interactively.

`accounts add` prompts for the store account's password and saves it with the
account configuration.

`accounts add` also prompts for an optional email sender and/or email recipient
address, for use if email summaries are enabled. These may be left blank to use
the sign in email instead.

### Signing in

The store sign in page will ask for a multi-factor authentication (MFA) code
when signing in from a new device (and occasionally on later sign ins).

After configuring a new account, it is recommended to run the sign in process
interactively to complete multi-factor authentication (MFA). Scheduled and
noninteractive invocations of safeway-coupons cannot obtain or enter MFA
verification codes.

To complete sign in for a newly-configured account, run:

=== "Standalone"

    ```sh
    safeway-coupons -a <account-name> --login-only
    ```

=== "Docker Compose"

    ```sh
    docker compose run --rm safeway-coupons -a <account-name> --login-only
    ```

where `<account-name>` is the name for the account configured with
`accounts add`.

safeway-coupons will attempt to sign in using the account's configured password.
When the site prompts for a multi-factor authentication (MFA) code,
safeway-coupons prompts to select an MFA method to use in the terminal.
Selecting a method requests the site to send a code via that method. On
receiving the code, enter it when prompted in the terminal.

If a later scheduled or noninteractive run of safeway-coupons is asked for an
MFA code, repeat this process to refresh the account's sign in session.

## Listing configured accounts

To list all configured accounts, run:

=== "Standalone"

    ```sh
    safeway-coupons accounts list
    ```

=== "Docker Compose"

    ```sh
    docker compose run --rm safeway-coupons accounts list
    ```

## Updating saved passwords

To update the saved password for a configured account, run:

=== "Standalone"

    ```sh
    safeway-coupons accounts set-password <account-name>
    ```

=== "Docker Compose"

    ```sh
    docker compose run --rm safeway-coupons accounts set-password <account-name>
    ```

## Removing accounts

To remove a configured account, run:

=== "Standalone"

    ```sh
    safeway-coupons accounts remove <account-name>
    ```

=== "Docker Compose"

    ```sh
    docker compose run --rm safeway-coupons accounts remove <account-name>
    ```

An account's persistent data, such as its browser profile, is not deleted
automatically. The `accounts remove` command shows the location of this
directory when an account is deleted.

## Accounts configuration file

Account configuration is stored within `accounts.toml` in the
[local config directory (see `user_config_dir`)][platformdirs-docs].

`accounts.toml` may be edited manually if desired. Contents are validated on
load using [Pydantic][pydantic].

### Location

To see the `accounts.toml` path, run:

=== "Standalone"

    ```sh
    safeway-coupons accounts path
    ```

=== "Docker Compose"

    ```sh
    docker compose run --rm safeway-coupons accounts path
    ```

### Example `accounts.toml`

Each account is named using a [TOML table][toml-table] name placed within the
top level `accounts` table, e.g. `[accounts.(name)]`. Account names are
converted to lower case and may not contain spaces or slashes.

An example `accounts.toml`:

```toml
[accounts.main]
brand = "safeway"
username = "safeway.account@example.com"
password = "base64:<base64-encoded password>"

# Optional summary email settings for "main" account
notify.email.to = "your.email@example.com"
notify.email.from = "sender@example.com"

[accounts.second]
brand = "albertsons"
username = "albertsons.account@example.com"
password = "base64:<base64-encoded password>"
notify.email.to = "other.email@example.com"  # Optional
```

## Migration from legacy configuration

### ini-style accounts file

=== "Standalone"

    safeway-coupons previously supported an ini-style accounts configuration
    file used with the now deprecated `-c`/`--accounts-config` option.

    To import accounts from a legacy ini-style accounts configuration file, run:

    ```sh
    safeway-coupons accounts import path/to/legacy/accounts/file
    ```

=== "Docker Compose"

    safeway-coupons previously supported an ini-style accounts configuration
    file used in Docker with the `SAFEWAY_ACCOUNTS_FILE` environment variable.

    To import accounts from a legacy ini-style accounts configuration file using
    `SAFEWAY_ACCOUNTS_FILE`:

    * Ensure the container mounts a volume at `/storage/config` similar to the
      `compose.yaml` example. (Keep the `SAFEWAY_ACCOUNTS_FILE` environment variable
      and volume mount until a later step.)
    * Convert the saved accounts to the new format and location by running:

    ```sh
    docker compose run --rm safeway-coupons accounts import
    ```

    * Remove the `SAFEWAY_ACCOUNTS_FILE` environment variable and associated volume
      mount from your Docker compose configuration (`compose.yaml`)
    * Restart the service:

    ```sh
    docker compose up -d
    ```

### Environment variables

safeway-coupons previously supported using environment variables to configure a
single account. If legacy account configuration environment variables are set,
a warning is logged and `accounts.toml` is ignored.

Legacy environment variable based account configuration may be removed in a
future release. To migrate:

=== "Standalone"

    * Unset environment variables beginning with `SAFEWAY_ACCOUNT_`
    * Configure the account by running:

    ```sh
    safeway-coupons accounts add safeway [account-name] [sign-in-email]
    ```

=== "Docker Compose"

    * Ensure the container mounts a volume at `/storage/config` similar to the
      `compose.yaml` example.
    * Remove environment variables beginning with `SAFEWAY_ACCOUNT_` from your
      Docker compose configuration (`compose.yaml`)
    * Configure the account by running:

    ```sh
    docker compose run --rm safeway-coupons accounts add safeway [account-name] [sign-in-email]
    ```

    * Restart the service:

    ```sh
    docker compose up -d
    ```

[platformdirs-docs]: https://platformdirs.readthedocs.io/en/stable/platforms.html
[pydantic]: https://pydantic.dev/docs/validation
[toml-table]: https://toml.io/en/v1.1.0#table
