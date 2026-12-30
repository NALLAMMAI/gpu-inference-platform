# Plans the whole cluster with made-up AWS answers: no account or credentials needed.
#   terraform init -backend=false && terraform test
mock_provider "aws" {
  mock_data "aws_iam_policy_document" { defaults = { json = "{\"Version\":\"2012-10-17\",\"Statement\":[]}" } }
  mock_data "aws_partition" { defaults = { partition = "aws", dns_suffix = "amazonaws.com" } }
  mock_data "aws_caller_identity" { defaults = { account_id = "111122223333", arn = "arn:aws:iam::111122223333:role/test" } }
  mock_data "aws_iam_session_context" { defaults = { issuer_arn = "arn:aws:iam::111122223333:role/test" } }
  mock_data "aws_region" { defaults = { region = "us-east-2" } }
  mock_data "aws_service_principal" { defaults = { name = "ec2.amazonaws.com" } }
}

run "plan" {
  command = plan
  assert {
    condition     = strcontains(file("../../karpenter/gpu-nodes.yaml"), "\n  role: ${local.node_role_name}\n")
    error_message = "karpenter/gpu-nodes.yaml must use the node role created here."
  }
  assert {
    condition     = length(regexall("karpenter.sh/discovery: ${local.name}\n", file("../../karpenter/gpu-nodes.yaml"))) == 3
    error_message = "karpenter/gpu-nodes.yaml must look for subnets, security groups and the held GPU tagged with this cluster's name."
  }
}

run "zones_outside_the_region_are_refused" {
  command = plan
  variables {
    zones = ["us-east-1a", "us-east-1b"]
  }
  expect_failures = [var.zones]
}
