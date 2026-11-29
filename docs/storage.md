---
title: Local data storage
icon: lucide/hard-drive
---

# Local data storage

safeway-coupons runs on your computer and only stores data on your computer.

To reduce how often store sign in prompts for multi-factor authentication (MFA)
verification codes, a persistent Google Chrome profile directory is created for
each store account and reused for logins with the same account.

## Default locations

Local data storage defaults to these locations:

* [User config directory (see `user_config_dir`)][platformdirs-docs] for user
  configuration such as accounts
* [User state directory (see `user_state_dir`)][platformdirs-docs] for
  persistent state such as browser profiles

To view local data storage locations, run:

=== "Standalone"

    ```sh
    safeway-coupons storage list
    ```

=== "Docker Compose"

    ```sh
    docker compose run --rm safeway-coupons storage list
    ```

## Accounts configuration file

To view the full path to the accounts configuration file (`accounts.toml`), run:

=== "Standalone"

    ```sh
    safeway-coupons accounts path
    ```

=== "Docker Compose"

    ```sh
    docker compose run --rm safeway-coupons accounts path
    ```

[platformdirs-docs]: https://platformdirs.readthedocs.io/en/stable/platforms.html
