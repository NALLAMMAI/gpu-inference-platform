variable "region" {
  type    = string
  default = "us-east-2"
}

# More zones give Karpenter more places to find a free g6.xlarge.
variable "zones" {
  type    = list(string)
  default = ["us-east-2a", "us-east-2b", "us-east-2c"]
  validation {
    condition     = length(var.zones) >= 2 && alltrue([for z in var.zones : startswith(z, var.region)])
    error_message = "EKS needs at least two zones, all in var.region."
  }
}

# Runs Karpenter, KEDA, Prometheus, the router and the load test.
variable "cpu_instance_type" {
  type    = string
  default = "m6a.xlarge" # 4 vCPUs, 16 GiB
}

locals {
  # karpenter/gpu-nodes.yaml uses these names too.
  name           = "gpu-inference-eks"
  node_role_name = "gpu-inference-eks-gpu-node"
}
