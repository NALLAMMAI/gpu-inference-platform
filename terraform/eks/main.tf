# Public subnets only. Nodes get public addresses to download images and weights, and
# their security group accepts nothing from the internet. Private subnets would need a
# NAT gateway, which charges for every GB: tens of GB for each new GPU node here.
module "vpc" {
  source  = "terraform-aws-modules/vpc/aws"
  version = "6.9.0"

  name           = local.name
  cidr           = "10.0.0.0/16"
  azs            = var.zones
  public_subnets = [for i, _ in var.zones : cidrsubnet("10.0.0.0/16", 4, i)]

  map_public_ip_on_launch = true
  public_subnet_tags      = { "karpenter.sh/discovery" = local.name }
}

module "eks" {
  source  = "terraform-aws-modules/eks/aws"
  version = "21.31.0"

  name               = local.name
  kubernetes_version = "1.36"
  # Never move into extended support, which costs extra per hour.
  upgrade_policy = { support_type = "STANDARD" }

  vpc_id     = module.vpc.vpc_id
  subnet_ids = module.vpc.public_subnets

  # GitHub's runners have no fixed addresses, so the API is reachable from anywhere.
  # Every request still needs an AWS identity that has access to the cluster.
  endpoint_public_access                   = true
  enable_cluster_creator_admin_permissions = true

  # The cluster lives for hours at a time: no log archive, and AWS's own key for secrets.
  enabled_log_types           = []
  create_cloudwatch_log_group = false
  create_kms_key              = false
  encryption_config           = null
  # Pods get AWS permissions through Pod Identity instead.
  enable_irsa = false

  addons = {
    vpc-cni                = { before_compute = true, most_recent = false }
    eks-pod-identity-agent = { before_compute = true, most_recent = false }
    kube-proxy             = { most_recent = false }
    coredns                = { most_recent = false }
  }

  eks_managed_node_groups = {
    cpu-pool = {
      ami_type       = "AL2023_x86_64_STANDARD"
      instance_types = [var.cpu_instance_type]
      min_size       = 1
      max_size       = 1
      desired_size   = 1
      labels         = { node-pool = "cpu-pool" }
      # GitHub's role (github-access.yaml) may only manage roles named after the cluster.
      iam_role_name = "${local.name}-cpu-node"
    }
  }

  # How Karpenter finds the security group for GPU nodes.
  node_security_group_tags = { "karpenter.sh/discovery" = local.name }
}

# What Karpenter needs in AWS: a role for itself, a role for the nodes it creates, and
# a queue that tells it when AWS is about to stop a node. The start workflow installs
# Karpenter itself with Helm, and then karpenter/gpu-nodes.yaml.
module "karpenter" {
  source  = "terraform-aws-modules/eks/aws//modules/karpenter"
  version = "21.31.0"

  cluster_name                  = module.eks.cluster_name
  iam_role_name                 = "${local.name}-karpenter"
  iam_policy_name               = "${local.name}-karpenter"
  node_iam_role_name            = local.node_role_name
  node_iam_role_use_name_prefix = false
  # Karpenter's permissions are longer than AWS allows for a separate policy (6,144
  # characters). Written directly on the role, they can be up to 10,240.
  enable_inline_policy = true
}
