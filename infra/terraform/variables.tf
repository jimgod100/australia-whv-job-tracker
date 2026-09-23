variable "subscription_id" {
  type = string
}
variable "name" {
  type    = string
  default = "whv-tracker"
  validation {
    condition     = can(regex("^[a-z][a-z0-9-]{2,18}$", var.name))
    error_message = "Use 3-19 lowercase letters, digits and hyphens, starting with a letter."
  }
}
variable "location" {
  type    = string
  default = "australiaeast"
}
variable "environment" {
  type    = string
  default = "dev"
  validation {
    condition     = contains(["dev", "stage", "prod"], var.environment)
    error_message = "Use dev, stage or prod."
  }
}
variable "backend_image" {
  type        = string
  description = "Public registry image reference, preferably pinned by digest."
}
variable "frontend_image" {
  type        = string
  description = "Public registry image reference, preferably pinned by digest."
}
variable "postgres_password" {
  type      = string
  sensitive = true
  validation {
    condition     = length(var.postgres_password) >= 20
    error_message = "Use a unique generated password of at least 20 characters."
  }
}
variable "api_token" {
  type      = string
  sensitive = true
  validation {
    condition     = length(var.api_token) >= 32
    error_message = "Use a unique generated token of at least 32 characters."
  }
}
variable "postgres_suffix" {
  type        = string
  description = "Globally unique lowercase suffix for PostgreSQL and Key Vault names."
  validation {
    condition     = can(regex("^[a-z0-9]{4,8}$", var.postgres_suffix))
    error_message = "Use 4-8 lowercase alphanumeric characters."
  }
}
