# Azure deployment readiness

This repository has not created or deployed any Azure resource. Terraform is a starting infrastructure definition, with private application ingress by default. It deliberately does not create a public unauthenticated personal tracker.

## Topology and cost

Both Next.js and FastAPI run in Azure Container Apps Consumption. Next.js needs a server for its authenticated API proxy, so a static export/Static Web Apps deployment is not interchangeable. PostgreSQL Flexible Server B1ms stores durable data in a delegated subnet with private DNS. Container Apps integrates with the VNet. Key Vault secrets are read through a user-assigned managed identity. Log Analytics collects platform/container logs. Application Insights is provisioned; application tracing instrumentation is a future step, not claimed as working.

PostgreSQL compute and 32 GB storage incur continuing charges. Log ingestion, Key Vault and Container Apps usage can also cost money. Scale-to-zero applications do not eliminate database costs. Availability and pricing vary by region. B1ms is an economical demonstration choice, not high availability. No private endpoints, gateways, Kubernetes or paid registry are required here.

## Before deployment

1. Build and test both Docker images; publish to a public GHCR repository using the manual image workflow. Keep images free of secrets. Use immutable digests in Terraform for real deployments.
2. Set up an Azure subscription, budget alert, quota and permissions. Key Vault role assignments require role-assignment privileges; RBAC propagation may delay initial secret creation.
3. Configure a secured remote Terraform state backend. Terraform state includes sensitive database passwords and secret values even when outputs are marked sensitive. The sample leaves backend configuration local for validation only; do not share state files.
4. Copy `example.tfvars` to an ignored personal `.tfvars` file. Supply unique credentials through `TF_VAR_postgres_password` and `TF_VAR_api_token`. Use a generated URL-safe secret; special characters are encoded in the URI.
5. Run `terraform init`, `terraform fmt -check`, `terraform validate`, then `terraform plan`. Inspect costs and access before deciding to run `terraform apply` yourself. This task does not run apply.

## Identity/access gate

The frontend ingress is internal. Before enabling public ingress, configure Azure Container Apps built-in authentication (Microsoft Entra ID or an appropriate identity provider), require login for every route including `/api/*`, and restrict authorized users to the owner. Then set the explicit `PUBLIC_ORIGIN` server variable to the HTTPS frontend origin. Verify unauthenticated requests cannot reach either the UI or proxy, and the backend stays internal with token validation. Merely setting an API token on the backend does not authenticate browser users.

The Terraform does not automate the external-account app registration. This is the explicit remaining deployment prerequisite. No credentials are requested for local development.

## Migrations and rollout

Local Docker runs Alembic at API startup. The cloud example limits replicas to one and uses single-revision mode; before a real production rollout, move migrations to an explicit one-shot Container Apps Job in the private network and deploy only after it succeeds. Test rollback with a restored database, not destructive migration downgrades. PostgreSQL backup retention is seven days; verify restore procedures before storing important records.

## Monitoring

Readiness/startup probes check database connectivity. Container logs flow to Log Analytics. The 1 GB daily workspace quota is a cost guardrail, not a hard total cost cap. Add application telemetry, alert rules and availability checks after actual deployment and verify each with a controlled failure.
