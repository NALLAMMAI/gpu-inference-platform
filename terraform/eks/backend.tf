terraform {
  # The state bucket and region are passed at init time so they aren't committed:
  #   terraform init -backend-config="bucket=<YOUR_STATE_BUCKET>" -backend-config="region=<REGION>"
  backend "s3" {
    key          = "eks/terraform.tfstate"
    encrypt      = true
    use_lockfile = true
  }
}
