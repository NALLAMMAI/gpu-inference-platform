variable "project_id" {
  type = string
}

# The cluster and both node pools live in this one zone. The region (for the
# provider) is worked out from it, so any zone with L4s can be used.
variable "zone" {
  type    = string
  default = "us-central1-a"
  validation {
    condition     = can(regex("^[a-z]+-[a-z]+[0-9]+-[a-z]$", var.zone))
    error_message = "zone must look like us-central1-a."
  }
}

locals {
  region = regex("^(.*)-[a-z]$", var.zone)[0]
}

variable "gpu_node_count" {
  type    = number
  default = 0
  validation {
    condition     = contains([0, 1], var.gpu_node_count)
    error_message = "Learning environment supports zero or one GPU nodes."
  }
}
