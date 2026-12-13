variable "region" {
  description = "AWS region for the S3 buckets (IAM itself is global)."
  type        = string
  default     = "eu-west-2"
}

variable "aws_profile" {
  description = "AWS CLI profile Terraform uses to authenticate."
  type        = string
  default     = "Solomon_Admin"
}

variable "prefix" {
  description = "Added to the start of every resource name so this setup does not clash with the console-built resources."
  type        = string
  default     = "tf"

  validation {
    condition     = can(regex("^[a-z0-9-]{1,10}$", var.prefix))
    error_message = "Prefix must be 1-10 characters: lowercase letters, numbers and hyphens only."
  }
}

# Each user mapped to the one group they belong to.
variable "users" {
  description = "IAM user name (without prefix) => group name (without prefix)."
  type        = map(string)
  default = {
    "Dev-1"     = "Developers"
    "Dev-2"     = "Developers"
    "Dev-3"     = "Developers"
    "Dev-4"     = "Developers"
    "Ops-1"     = "Operations"
    "Ops-2"     = "Operations"
    "Finance-1" = "Finance"
    "Analyst-1" = "Analysts"
    "Analyst-2" = "Analysts"
    "Analyst-3" = "Analysts"
  }
}
