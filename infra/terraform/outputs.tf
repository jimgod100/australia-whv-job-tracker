output "resource_group" {
  value = azurerm_resource_group.main.name
}
output "frontend_internal_fqdn" {
  value = azurerm_container_app.frontend.ingress[0].fqdn
}
output "backend_internal_fqdn" {
  value = azurerm_container_app.backend.ingress[0].fqdn
}
output "key_vault_name" {
  value = azurerm_key_vault.main.name
}
output "application_insights_connection_string" {
  value     = azurerm_application_insights.main.connection_string
  sensitive = true
}
