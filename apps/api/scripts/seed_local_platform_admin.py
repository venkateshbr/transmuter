"""Create an Auth-only platform administrator exclusively on local Supabase (#607)."""

import os
from urllib.parse import urlparse

from supabase import create_client

from seed_dev import find_auth_user_id_by_email, required_seed_password


def main() -> None:
    url = os.environ["SUPABASE_LOCAL_URL"]
    if os.environ.get("SUPABASE_TARGET") != "local" or urlparse(url).hostname not in {
        "localhost", "127.0.0.1",
    }:
        raise RuntimeError("Platform browser fixture is restricted to local Supabase")
    client = create_client(url, os.environ["SUPABASE_LOCAL_SERVICE_KEY"])
    email = "platform-admin@ishirock.dev"
    payload = {
        "password": required_seed_password(),
        "email_confirm": True,
        "app_metadata": {"role": "platform_admin", "platform_admin": True},
        "user_metadata": {},
    }
    existing = find_auth_user_id_by_email(client, email)
    if existing:
        client.auth.admin.update_user_by_id(existing, payload)
    else:
        client.auth.admin.create_user({"email": email, **payload})
    print("Local Auth-only platform browser fixture ready (password not printed)")


if __name__ == "__main__":
    main()
