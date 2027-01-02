# EKS cluster (Stage 5)

First served a model on January 1, 2027, with one GPU. Two GPUs and autoscaling haven't run yet. The plan and results are in [`docs/stage-5.md`](../../docs/stage-5.md).

## One-time setup

1. In the AWS console, switch to **us-east-2** and open **CloudFormation → Create stack → With new resources**.
2. Choose **Upload a template file** and pick [`github-access.yaml`](github-access.yaml). Name the stack `gpu-inference-github-access` and keep the default parameter.
3. On the last page, tick the box that says CloudFormation might create IAM resources with custom names, then submit.
4. When it says `CREATE_COMPLETE`, open the **Outputs** tab. In the GitHub repository, under **Settings → Secrets and variables → Actions**, add:
   - **secret** `AWS_ROLE_ARN` = `RoleArn` (a secret, because it contains the account number and the logs are public)
   - **variable** `AWS_STATE_BUCKET` = `StateBucketName`
5. Run the **Publish Router Image** workflow. Then open the `llm-router` package on GitHub and set its visibility to **public**, so EKS can download it.

If the stack fails because a provider for `token.actions.githubusercontent.com` already exists, the account has one from another project; the template then needs to use that one.

## Workflows

All of them run from `main`.

| Workflow | Confirmation | What it does |
| --- | --- | --- |
| EKS Plan | none | Shows what Start would create. Creates nothing |
| Start EKS Cluster | `START_EKS` | Cluster, one CPU node, Karpenter, monitoring, KEDA. No GPU. Sets a timer that destroys it all after `destroy_after_hours` (4 by default) |
| Destroy EKS Later | `DESTROY_EKS_LATER` | Replaces that timer, to give the cluster more or less time |
| Deploy vLLM and Router | `DEPLOY_EKS` | vLLM with 1, 2 or automatic replicas, and the router. Karpenter creates one L4 node per replica |
| Run Benchmark (EKS) | `RUN_EKS_BENCHMARK` | Load-tests the running vLLM from a pod on the CPU node, directly, through the router, or both. Creates no node |
| Destroy EKS | `DESTROY_EKS` | Removes the GPU nodes, then everything Terraform created, then checks that no machine is left |

The cluster bills from Start until Destroy, even with no GPU.
