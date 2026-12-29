output "cluster_name" { value = module.eks.cluster_name }
output "region" { value = var.region }
output "karpenter_queue_name" { value = module.karpenter.queue_name }
