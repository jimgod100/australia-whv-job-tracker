subscription_id = "REPLACE-WITH-SUBSCRIPTION-ID"
name            = "whv-tracker"
environment     = "dev"
location        = "australiaeast"
postgres_suffix = "replace1"
backend_image   = "ghcr.io/YOUR-ACCOUNT/whv-api:YOUR-TAG"
frontend_image  = "ghcr.io/YOUR-ACCOUNT/whv-web:YOUR-TAG"
# Supply TF_VAR_postgres_password and TF_VAR_api_token in your shell, never in Git.
