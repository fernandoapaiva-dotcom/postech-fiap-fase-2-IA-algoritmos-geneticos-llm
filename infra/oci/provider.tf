# =============================================================================
# Provedor OCI (Oracle Cloud Infrastructure)
# -----------------------------------------------------------------------------
# Este Terraform foi feito para rodar no OCI Resource Manager (o "Terraform
# gerenciado" da própria Oracle). Lá a autenticação é automática: não é preciso
# colocar chave de API, usuário nem fingerprint aqui. O Resource Manager também
# preenche sozinho as variáveis tenancy_ocid, compartment_ocid e region.
# =============================================================================
terraform {
  required_version = ">= 1.5"
  required_providers {
    oci = {
      source  = "oracle/oci"
      version = ">= 6.0.0"
    }
  }
}

provider "oci" {
  region = var.region
}
